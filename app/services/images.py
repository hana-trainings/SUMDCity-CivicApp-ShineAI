"""Get a photo ready to send to OpenAI (CITY-003, NFR-IMG-01, NFR-IMG-02).

    from app.services.images import ImageError, prepare
    try:
        jpeg_bytes = prepare(photo_bytes, "pothole.png")
    except ImageError as error:
        show(str(error))  # already friendly

prepare() checks the type and size, removes ALL metadata (EXIF, including GPS location),
shrinks the long side to 1024 px and returns new JPEG bytes. Nothing is written to disk.
"""

import base64
from io import BytesIO
from pathlib import PurePath

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_BYTES = 5 * 1024 * 1024  # 5 MB (NFR-IMG-01)
MAX_SIDE = 1024  # pixels on the long side; enough for the model, small to send
JPEG_QUALITY = 85
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}  # what Pillow reports after reading the file

WRONG_TYPE_MESSAGE = "Please upload a JPG or PNG photo."
TOO_BIG_MESSAGE = "That photo is bigger than 5 MB. Please choose a smaller one."
UNREADABLE_MESSAGE = (
    "I couldn't open that photo. Please upload a JPG or PNG "
    "(iPhone HEIC photos can be shared as JPG)."
)


class ImageError(Exception):
    """The photo can't be used. str(error) is a friendly message for the user."""


def _check_extension(filename: str) -> None:
    """Only check when we know the name; the camera may not give one."""
    if filename and PurePath(filename).suffix.lower() not in ALLOWED_EXTENSIONS:
        raise ImageError(WRONG_TYPE_MESSAGE)


def _open(data: bytes) -> Image.Image:
    """Open and fully decode the image, or raise ImageError (HEIC, broken files...)."""
    try:
        image = Image.open(BytesIO(data))
        image.load()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, ValueError):
        raise ImageError(UNREADABLE_MESSAGE) from None
    # Check the real content, not just the name: a renamed HEIC file says ".jpg".
    if image.format not in ALLOWED_FORMATS:
        raise ImageError(WRONG_TYPE_MESSAGE)
    return image


def _to_rgb(image: Image.Image) -> Image.Image:
    """JPEG has no transparency, so put see-through PNG/WEBP pixels on white."""
    if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, (255, 255, 255))
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return image.convert("RGB")


def prepare(data: bytes, filename: str = "") -> bytes:
    """Return clean JPEG bytes (no metadata, long side <= 1024 px). Raises ImageError."""
    if len(data) > MAX_BYTES:
        raise ImageError(TOO_BIG_MESSAGE)
    _check_extension(filename)
    image = _open(data)
    # Phones store "rotate me" in EXIF. Apply it now, because the EXIF is about to be removed
    # and the photo would otherwise reach the model sideways.
    image = ImageOps.exif_transpose(image)
    image = _to_rgb(image)
    image.thumbnail((MAX_SIDE, MAX_SIDE))
    # Copy ONLY the pixels into a brand-new image. The new image has no EXIF, GPS, ICC or
    # comments, so no metadata can sneak through (NFR-IMG-01).
    clean = Image.new("RGB", image.size)
    clean.paste(image)
    output = BytesIO()
    clean.save(output, format="JPEG", quality=JPEG_QUALITY)
    return output.getvalue()


def to_data_url(jpeg_bytes: bytes) -> str:
    """Prepared JPEG bytes as a base64 data URL, the way OpenAI accepts images inline."""
    return "data:image/jpeg;base64," + base64.b64encode(jpeg_bytes).decode("ascii")
