import shutil
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile, status

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
DOCUMENT_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".pdf"}
MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB


def upload_file(
    file: UploadFile,
    folder: str = "profiles",
    allowed_extensions: set[str] | None = None,
    max_size_bytes: int = MAX_FILE_SIZE_BYTES,
) -> str:
    """Validate and securely store an uploaded file, returning its relative URL path."""
    extensions = allowed_extensions or IMAGE_EXTENSIONS
    extension = Path(file.filename or "").suffix.lower()

    if extension not in extensions:
        allowed_list = ", ".join(sorted(extensions))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file type. Allowed types: {allowed_list}",
        )

    safe_folder = Path(folder).name
    if not safe_folder:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid upload folder",
        )

    upload_dir = Path("uploads") / safe_folder
    upload_dir.mkdir(parents=True, exist_ok=True)

    filename = f"{uuid4().hex}{extension}"
    file_path = upload_dir / filename

    total_bytes = 0
    try:
        with file_path.open("wb") as buffer:
            while chunk := file.file.read(1024 * 1024):
                total_bytes += len(chunk)
                if total_bytes > max_size_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"File size exceeds {max_size_bytes // (1024 * 1024)} MB limit",
                    )
                buffer.write(chunk)
    except Exception:
        if file_path.exists():
            file_path.unlink(missing_ok=True)
        raise

    if total_bytes == 0:
        file_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty",
        )

    return f"/uploads/{safe_folder}/{filename}"
