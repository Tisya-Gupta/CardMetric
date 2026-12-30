"""Checks uploaded files by their content and rebuilds images, so nothing but the picture is kept."""

import io
from typing import Literal

from PIL import Image, ImageOps, UnidentifiedImageError

MAX_PIXELS = 40_000_000
MAX_SIDE = 2200


class UnreadableImage(Exception):
    pass


def file_kind(data: bytes) -> Literal["IMAGE", "PDF"] | None:
    """Decided by the first bytes. The file name and the type the browser reports are ignored."""
    if data.startswith(b"%PDF-"):
        return "PDF"
    if data.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")) or (
        data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    ):
        return "IMAGE"
    return None


def clean_image(data: bytes) -> bytes:
    """A new upright JPEG. Location, camera data and anything hidden in the original file are gone."""
    try:
        with Image.open(io.BytesIO(data), formats=("JPEG", "PNG", "WEBP", "TIFF")) as image:
            if image.width * image.height > MAX_PIXELS:
                raise UnreadableImage("The picture is too large. Use one under 40 megapixels")
            upright = ImageOps.exif_transpose(image)
            if upright.has_transparency_data:
                layer = upright.convert("RGBA")
                upright = Image.new("RGB", layer.size, "white")
                upright.paste(layer, mask=layer.getchannel("A"))
            picture = upright.convert("RGB")
    except UnreadableImage:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, ValueError, SyntaxError) as exc:
        raise UnreadableImage("The picture could not be opened") from exc
    picture.thumbnail((MAX_SIDE, MAX_SIDE))
    output = io.BytesIO()
    picture.save(output, "JPEG", quality=85)
    return output.getvalue()
