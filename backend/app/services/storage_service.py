from io import BytesIO
from pathlib import Path
from uuid import uuid4
from fastapi import HTTPException, UploadFile, status
from PIL import Image, UnidentifiedImageError


ALLOWED_IMAGE_FORMATS = {
    "JPEG": ("jpg", "image/jpeg"),
    "PNG": ("png", "image/png"),
    "WEBP": ("webp", "image/webp"),
}


async def save_validated_image(
    upload: UploadFile,
    target_dir: Path,
    max_bytes: int,
    max_dimension: int = 1600,
) -> str:
    """Validate image via Pillow, strip metadata, resize if huge, and persist with random UUID name."""
    raw = await upload.read()
    if not raw:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="上传的图片不能为空",
        )
    if len(raw) > max_bytes:
        max_mb = round(max_bytes / (1024 * 1024), 1)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"图片大小不能超过 {max_mb} MB",
        )

    try:
        with Image.open(BytesIO(raw)) as img:
            img_format = (img.format or "").upper()
            if img_format not in ALLOWED_IMAGE_FORMATS:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="仅支持 JPG、PNG、WEBP 格式的图片",
                )
            ext, _ = ALLOWED_IMAGE_FORMATS[img_format]

            # Normalize image to strip EXIF and prevent polyglot payloads
            if img_format == "JPEG" and img.mode not in ("RGB", "L"):
                processed = img.convert("RGB")
            elif img.mode == "P":
                processed = img.convert("RGBA")
            else:
                processed = img.copy()

            if max(processed.size) > max_dimension:
                processed.thumbnail((max_dimension, max_dimension), Image.Resampling.LANCZOS)

            target_dir.mkdir(parents=True, exist_ok=True)
            filename = f"{uuid4().hex}.{ext}"
            save_path = target_dir / filename

            save_kwargs = {}
            if img_format == "JPEG":
                save_kwargs = {"quality": 85, "optimize": True}
            elif img_format == "WEBP":
                save_kwargs = {"quality": 85}
            elif img_format == "PNG":
                save_kwargs = {"optimize": True}

            processed.save(save_path, format=img_format, **save_kwargs)
            return filename
    except HTTPException:
        raise
    except (UnidentifiedImageError, OSError) as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="无法解析上传的图片，请确认是有效的截图文件",
        ) from exc


def safe_resolve_media_path(base_dir: Path, filename: str) -> Path:
    """Prevent path traversal when serving stored image files."""
    if not filename or "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="图片不存在")
    resolved = (base_dir / filename).resolve()
    if resolved.parent != base_dir.resolve() or not resolved.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="图片不存在")
    return resolved


def remove_file_quietly(base_dir: Path, filename: str) -> None:
    """Delete an obsolete media file if it safely exists."""
    if not filename or "/" in filename or "\\" in filename or ".." in filename:
        return
    target = (base_dir / filename).resolve()
    if target.parent == base_dir.resolve() and target.is_file():
        target.unlink(missing_ok=True)
