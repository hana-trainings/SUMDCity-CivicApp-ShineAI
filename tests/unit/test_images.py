"""Tests for image prep (CITY-003, NFR-IMG-01). Test images are built in memory."""

from io import BytesIO

import pytest
from PIL import ExifTags, Image

from app.services import images


def make_image(
    fmt: str = "JPEG", size: tuple[int, int] = (2000, 1500), mode: str = "RGB", gps: bool = False
) -> bytes:
    image = Image.new(mode, size, (200, 80, 40) if mode == "RGB" else (200, 80, 40, 128))
    exif = Image.Exif()
    if gps:
        exif[ExifTags.Base.Make] = "TestCam"
        gps_ifd = exif.get_ifd(ExifTags.IFD.GPSInfo)
        gps_ifd[ExifTags.GPS.GPSLatitudeRef] = "N"
        gps_ifd[ExifTags.GPS.GPSLatitude] = (38.0, 35.0, 24.0)
        gps_ifd[ExifTags.GPS.GPSLongitudeRef] = "W"
        gps_ifd[ExifTags.GPS.GPSLongitude] = (121.0, 18.0, 6.0)
    buffer = BytesIO()
    if gps:
        image.save(buffer, format=fmt, exif=exif)
    else:
        image.save(buffer, format=fmt)
    return buffer.getvalue()


def open_bytes(data: bytes) -> Image.Image:
    return Image.open(BytesIO(data))


def test_gps_and_all_exif_are_removed():
    original = make_image(gps=True)
    # Make sure the test photo really carries GPS data before prep.
    assert open_bytes(original).getexif().get_ifd(ExifTags.IFD.GPSInfo)

    cleaned = open_bytes(images.prepare(original, "pothole.jpg"))
    assert cleaned.format == "JPEG"
    assert len(cleaned.getexif()) == 0
    assert not cleaned.getexif().get_ifd(ExifTags.IFD.GPSInfo)
    assert "exif" not in cleaned.info
    assert b"Exif" not in images.prepare(original, "pothole.jpg")


def test_long_side_shrinks_to_1024():
    cleaned = open_bytes(images.prepare(make_image(size=(3000, 1500)), "big.jpg"))
    assert cleaned.size == (1024, 512)


def test_small_image_is_not_enlarged():
    cleaned = open_bytes(images.prepare(make_image(size=(400, 300)), "small.jpg"))
    assert cleaned.size == (400, 300)


@pytest.mark.parametrize(("fmt", "name"), [("PNG", "a.png"), ("WEBP", "a.webp")])
def test_png_and_webp_become_jpeg(fmt, name):
    data = make_image(fmt=fmt, size=(600, 400), mode="RGBA")
    assert open_bytes(images.prepare(data, name)).format == "JPEG"


def test_camera_photo_without_a_name_is_accepted():
    assert open_bytes(images.prepare(make_image(size=(300, 200)))).format == "JPEG"


def test_too_big_is_refused():
    with pytest.raises(images.ImageError, match="5 MB"):
        images.prepare(b"0" * (images.MAX_BYTES + 1), "huge.jpg")


@pytest.mark.parametrize("name", ["photo.heic", "notes.pdf", "image.gif"])
def test_other_file_types_are_refused(name):
    with pytest.raises(images.ImageError, match="JPG or PNG"):
        images.prepare(make_image(size=(100, 100)), name)


def test_unreadable_file_is_refused_with_friendly_message():
    # e.g. an iPhone HEIC photo renamed to .jpg: Pillow can't read it.
    with pytest.raises(images.ImageError, match="JPG or PNG"):
        images.prepare(b"\x00\x00\x00\x18ftypheic" + b"\x00" * 100, "IMG_0001.jpg")


def test_real_gif_content_is_refused_even_if_named_jpg():
    buffer = BytesIO()
    Image.new("RGB", (50, 50)).save(buffer, format="GIF")
    with pytest.raises(images.ImageError, match="JPG or PNG"):
        images.prepare(buffer.getvalue(), "renamed.jpg")


def test_prepare_writes_nothing_to_disk(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    images.prepare(make_image(gps=True), "pothole.jpg")
    assert list(tmp_path.iterdir()) == []
