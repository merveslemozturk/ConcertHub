"""Local, concert-specific artwork storage."""

from io import BytesIO
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from PIL import Image, ImageOps, UnidentifiedImageError

from app.services.auth import Actor, require_role

ARTWORK_DIRECTORY = Path(__file__).resolve().parents[1] / "assets" / "uploads"
MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_IMAGE_PIXELS = 20_000_000
SUPPORTED_FORMATS = {"JPEG", "PNG", "WEBP"}


def uploaded_concert_image(concert_id: int) -> Path | None:
    """Return artwork stored for this concert, if it exists."""
    path = ARTWORK_DIRECTORY / f"concert-{int(concert_id)}.jpg"
    return path if path.is_file() else None


def save_concert_image(actor: Actor, concert_id: int, content: bytes) -> Path:
    """Validate an admin upload, normalize it to JPEG, and replace atomically."""
    require_role(actor, "ADMIN")
    if not content:
        raise ValueError("Choose an image before saving.")
    if len(content) > MAX_IMAGE_BYTES:
        raise ValueError("The image must be 5 MB or smaller.")

    try:
        with Image.open(BytesIO(content)) as probe:
            if probe.format not in SUPPORTED_FORMATS:
                raise ValueError("Use a JPG, PNG, or WEBP image.")
            if probe.width * probe.height > MAX_IMAGE_PIXELS:
                raise ValueError("The image dimensions are too large.")
            probe.verify()

        with Image.open(BytesIO(content)) as source:
            image = ImageOps.exif_transpose(source)
            if image.mode in ("RGBA", "LA") or (
                image.mode == "P" and "transparency" in image.info
            ):
                rgba = image.convert("RGBA")
                image = Image.new("RGB", rgba.size, "#ffffff")
                image.paste(rgba, mask=rgba.getchannel("A"))
            else:
                image = image.convert("RGB")
            image.thumbnail((2400, 1600), Image.Resampling.LANCZOS)
            normalized = BytesIO()
            image.save(normalized, format="JPEG", quality=88, optimize=True)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError) as error:
        raise ValueError("The uploaded file is not a valid supported image.") from error

    ARTWORK_DIRECTORY.mkdir(parents=True, exist_ok=True)
    destination = ARTWORK_DIRECTORY / f"concert-{int(concert_id)}.jpg"
    temporary_path: Path | None = None
    try:
        with NamedTemporaryFile(
            dir=ARTWORK_DIRECTORY,
            prefix=f".concert-{int(concert_id)}-",
            suffix=".tmp",
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            temporary_file.write(normalized.getvalue())
        os.replace(temporary_path, destination)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)

    return destination
