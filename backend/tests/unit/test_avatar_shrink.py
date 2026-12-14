"""Avatar downscaling keeps transparency readable and falls back safely."""

from io import BytesIO

from PIL import Image

from app.service.users import AuthService


def _png(size: tuple[int, int], mode: str = "RGBA") -> bytes:
    colour = (255, 0, 0, 0) if mode == "RGBA" else (255, 0, 0)
    out = BytesIO()
    Image.new(mode, size, colour).save(out, format="PNG")
    return out.getvalue()


def test_downscales_and_caps_at_512() -> None:
    data, content_type, name = AuthService._shrink_avatar(
        _png((1024, 768)), "image/png", "me.png"
    )

    assert content_type == "image/jpeg"
    assert name == "me.jpg"
    assert Image.open(BytesIO(data)).size == (512, 384)


def test_transparent_pixels_become_white_not_black() -> None:
    data, _, _ = AuthService._shrink_avatar(_png((64, 64)), "image/png", "me.png")

    red, green, blue = Image.open(BytesIO(data)).convert("RGB").getpixel((0, 0))
    assert min(red, green, blue) > 240


def test_undecodable_bytes_are_kept_as_is() -> None:
    payload = b"not an image"

    assert AuthService._shrink_avatar(payload, "image/heic", "x.heic") == (
        payload,
        "image/heic",
        "x.heic",
    )
