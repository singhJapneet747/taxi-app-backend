"""add vehicle verification and booking assigned vehicle

Revision ID: a1b2c3d4e5f6
Revises: 700d48ec2020
Create Date: 2026-12-07

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a1b2c3d4e5f6"
down_revision: Union[str, Sequence[str], None] = "700d48ec2020"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "vehicles",
        sa.Column(
            "verification_status",
            sa.String(length=20),
            server_default="pending",
            nullable=False,
        ),
    )
    op.create_index(
        op.f("ix_vehicles_verification_status"),
        "vehicles",
        ["verification_status"],
        unique=False,
    )
    op.add_column(
        "bookings",
        sa.Column("assigned_vehicle_id", sa.Integer(), nullable=True),
    )
    op.create_index(
        op.f("ix_bookings_assigned_vehicle_id"),
        "bookings",
        ["assigned_vehicle_id"],
        unique=False,
    )
    op.create_foreign_key(
        "fk_bookings_assigned_vehicle_id_vehicles",
        "bookings",
        "vehicles",
        ["assigned_vehicle_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_bookings_assigned_vehicle_id_vehicles",
        "bookings",
        type_="foreignkey",
    )
    op.drop_index(
        op.f("ix_bookings_assigned_vehicle_id"),
        table_name="bookings",
    )
    op.drop_column("bookings", "assigned_vehicle_id")
    op.drop_index(
        op.f("ix_vehicles_verification_status"),
        table_name="vehicles",
    )
    op.drop_column("vehicles", "verification_status")
