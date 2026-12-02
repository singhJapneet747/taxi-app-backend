import hashlib
import hmac
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, Optional
from uuid import uuid4

import httpx
from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.booking import Booking
from app.models.payment import PaymentTransaction
from app.models.user import User, UserRole
from app.modules.payment.schema import (
    CreatePaymentOrderRequest,
    RefundPaymentRequest,
    VerifyPaymentRequest,
)
from app.services.notifications import create_notification

_ONLINE_METHODS = {"razorpay", "card", "upi", "netbanking", "online"}


def _razorpay_configured() -> bool:
    return (
        settings.PAYMENT_GATEWAY.lower() == "razorpay"
        and bool(settings.RAZORPAY_KEY_ID)
        and bool(settings.RAZORPAY_KEY_SECRET)
    )


async def create_payment_order(
    db: Session,
    *,
    current_user: User,
    payload: CreatePaymentOrderRequest,
) -> Dict[str, Any]:
    booking = db.get(Booking, payload.booking_id)
    if not booking:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Booking not found",
        )

    is_admin = int(current_user.role) == int(UserRole.ADMIN)
    if not is_admin and booking.customer_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to pay for this booking",
        )

    if booking.status == "cancelled":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot create payment order for a cancelled booking",
        )

    if booking.payment_status == "paid":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Booking has already been paid",
        )

    amount = round(float(booking.final_fare), 2)
    if payload.amount is not None and abs(payload.amount - amount) > 0.5:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Payment amount must match booking fare ({amount})",
        )

    method = payload.method.strip().lower()
    if method not in _ONLINE_METHODS | {"wallet", "cash"}:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported payment method. Use razorpay, card, upi, wallet, or cash",
        )

    if method == "wallet":
        if float(current_user.wallet_balance or 0) < amount:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Insufficient wallet balance",
            )
        order_id = f"wlt_ord_{uuid4().hex[:14]}"
        tx = PaymentTransaction(
            booking_id=booking.id,
            user_id=booking.customer_id,
            order_id=order_id,
            amount=amount,
            currency="INR",
            method="wallet",
            gateway="wallet",
            status="created",
        )
        db.add(tx)
        db.commit()
        db.refresh(tx)
        return {
            "order_id": tx.order_id,
            "amount": tx.amount,
            "currency": tx.currency,
            "method": tx.method,
            "gateway": tx.gateway,
            "booking_id": tx.booking_id,
            "key_id": None,
            "status": tx.status,
        }

    if method == "cash":
        order_id = f"csh_ord_{uuid4().hex[:14]}"
        tx = PaymentTransaction(
            booking_id=booking.id,
            user_id=booking.customer_id,
            order_id=order_id,
            amount=amount,
            currency="INR",
            method="cash",
            gateway="cash",
            status="pending",
        )
        db.add(tx)
        db.commit()
        db.refresh(tx)
        return {
            "order_id": tx.order_id,
            "amount": tx.amount,
            "currency": tx.currency,
            "method": tx.method,
            "gateway": tx.gateway,
            "booking_id": tx.booking_id,
            "key_id": None,
            "status": tx.status,
        }

    # Online payment gateway path
    if not _razorpay_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Online payment gateway credentials are not configured. "
                "Set PAYMENT_GATEWAY=razorpay, RAZORPAY_KEY_ID, and RAZORPAY_KEY_SECRET in .env "
                "(or use 'wallet' or 'cash' payment method)."
            ),
        )

    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(
            "https://api.razorpay.com/v1/orders",
            auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET),
            json={
                "amount": int(round(amount * 100)),
                "currency": "INR",
                "receipt": f"booking_{booking.id}",
            },
        )
    if resp.status_code not in (200, 201):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Payment gateway failed to create order",
        )

    rzp_order = resp.json()
    tx = PaymentTransaction(
        booking_id=booking.id,
        user_id=booking.customer_id,
        order_id=rzp_order["id"],
        amount=amount,
        currency=rzp_order.get("currency", "INR"),
        method=method,
        gateway="razorpay",
        status="created",
    )
    db.add(tx)
    db.commit()
    db.refresh(tx)
    return {
        "order_id": tx.order_id,
        "amount": tx.amount,
        "currency": tx.currency,
        "method": tx.method,
        "gateway": tx.gateway,
        "booking_id": tx.booking_id,
        "key_id": settings.RAZORPAY_KEY_ID,
        "status": tx.status,
    }


def verify_payment(
    db: Session,
    *,
    current_user: User,
    payload: VerifyPaymentRequest,
) -> PaymentTransaction:
    tx = db.execute(
        select(PaymentTransaction).where(
            PaymentTransaction.order_id == payload.order_id,
            PaymentTransaction.booking_id == payload.booking_id,
        )
    ).scalar_one_or_none()
    if not tx:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payment order not found",
        )

    booking = db.get(Booking, tx.booking_id)
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    is_admin = int(current_user.role) == int(UserRole.ADMIN)
    is_owner = tx.user_id == current_user.id
    is_assigned_driver = booking.driver_id == current_user.id

    if tx.status == "paid":
        return tx

    if tx.gateway == "wallet":
        if not (is_owner or is_admin):
            raise HTTPException(status_code=403, detail="Not authorized to verify this wallet payment")
        payer = db.get(User, tx.user_id)
        if not payer or Decimal(str(payer.wallet_balance)) < Decimal(str(tx.amount)):
            raise HTTPException(status_code=400, detail="Insufficient wallet balance")
        payer.wallet_balance = Decimal(str(payer.wallet_balance)) - Decimal(str(tx.amount))
        tx.payment_id = payload.payment_id or f"wlt_pay_{uuid4().hex[:12]}"
        tx.status = "paid"
        booking.payment_status = "paid"

    elif tx.gateway == "cash":
        if not (is_assigned_driver or is_admin):
            raise HTTPException(
                status_code=403,
                detail="Only the assigned driver or admin can confirm cash payment",
            )
        tx.payment_id = payload.payment_id or f"csh_pay_{uuid4().hex[:12]}"
        tx.status = "paid"
        booking.payment_status = "paid"

    elif tx.gateway == "razorpay":
        if not (is_owner or is_admin):
            raise HTTPException(status_code=403, detail="Not authorized to verify this payment")
        if not _razorpay_configured():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Payment gateway credentials are not configured for signature verification",
            )
        if not payload.payment_id or not payload.signature:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="payment_id and signature are required to verify gateway payment",
            )
        expected_sig = hmac.new(
            settings.RAZORPAY_KEY_SECRET.encode("utf-8"),
            f"{payload.order_id}|{payload.payment_id}".encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(expected_sig, payload.signature):
            tx.status = "failed"
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid payment signature",
            )
        tx.payment_id = payload.payment_id
        tx.signature = payload.signature
        tx.status = "paid"
        booking.payment_status = "paid"

    create_notification(
        db,
        user_id=tx.user_id,
        title="Payment Successful",
        message=f"Payment of {tx.amount:.2f} {tx.currency} for booking #{tx.booking_id} was verified.",
        notification_type="payment",
        reference_id=tx.booking_id,
    )
    db.commit()
    db.refresh(tx)
    return tx


def list_payment_history(
    db: Session,
    *,
    current_user: User,
    status_filter: Optional[str] = None,
    page: int = 1,
    limit: int = 20,
) -> Dict[str, Any]:
    filters = []
    role = int(current_user.role)
    if role == int(UserRole.CUSTOMER):
        filters.append(PaymentTransaction.user_id == current_user.id)
    elif role == int(UserRole.RIDER):
        driver_booking_ids = select(Booking.id).where(Booking.driver_id == current_user.id)
        filters.append(PaymentTransaction.booking_id.in_(driver_booking_ids))

    if status_filter and status_filter.strip():
        filters.append(PaymentTransaction.status == status_filter.strip().lower())

    total = db.scalar(select(func.count(PaymentTransaction.id)).where(*filters)) or 0
    offset = (page - 1) * limit
    items = list(
        db.scalars(
            select(PaymentTransaction)
            .where(*filters)
            .order_by(PaymentTransaction.id.desc())
            .offset(offset)
            .limit(limit)
        ).all()
    )
    return {"results": items, "count": total}


async def refund_payment(
    db: Session,
    *,
    current_user: User,
    payload: RefundPaymentRequest,
) -> PaymentTransaction:
    ident = payload.payment_id.strip()
    conditions = [
        PaymentTransaction.payment_id == ident,
        PaymentTransaction.order_id == ident,
    ]
    if ident.isdigit():
        conditions.append(PaymentTransaction.id == int(ident))

    tx = db.execute(select(PaymentTransaction).where(or_(*conditions))).scalar_one_or_none()
    if not tx:
        raise HTTPException(status_code=404, detail="Payment transaction not found")

    is_admin = int(current_user.role) == int(UserRole.ADMIN)
    if not is_admin and tx.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not authorized to refund this payment")

    if tx.status == "refunded":
        raise HTTPException(status_code=400, detail="Payment has already been refunded")
    if tx.status != "paid":
        raise HTTPException(status_code=400, detail="Only paid transactions can be refunded")

    booking = db.get(Booking, tx.booking_id)

    if tx.gateway == "wallet":
        payer = db.get(User, tx.user_id)
        if payer:
            payer.wallet_balance = Decimal(str(payer.wallet_balance)) + Decimal(str(tx.amount))
        tx.refund_id = f"wlt_rfnd_{uuid4().hex[:12]}"
    elif tx.gateway == "cash":
        if not is_admin:
            raise HTTPException(status_code=403, detail="Admin authorization required for cash refund")
        tx.refund_id = f"csh_rfnd_{uuid4().hex[:12]}"
    elif tx.gateway == "razorpay":
        if not _razorpay_configured():
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Payment gateway credentials are not configured for refunds",
            )
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                f"https://api.razorpay.com/v1/payments/{tx.payment_id}/refund",
                auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET),
                json={"amount": int(round(tx.amount * 100))},
            )
        if resp.status_code not in (200, 201):
            raise HTTPException(status_code=502, detail="Payment gateway refund failed")
        tx.refund_id = resp.json().get("id")

    tx.status = "refunded"
    tx.refund_reason = payload.reason.strip() if payload.reason else None
    tx.refunded_at = datetime.now(timezone.utc)
    if booking:
        booking.payment_status = "refunded"

    create_notification(
        db,
        user_id=tx.user_id,
        title="Payment Refunded",
        message=f"Refund of {tx.amount:.2f} {tx.currency} for booking #{tx.booking_id} was processed.",
        notification_type="payment",
        reference_id=tx.booking_id,
    )
    db.commit()
    db.refresh(tx)
    return tx
