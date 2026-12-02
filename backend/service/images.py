"""Utilidades de imagen compartidas (Pillow). Todas son síncronas y pesadas: llamarlas
con ``asyncio.to_thread``."""

import io
import math

from PIL import Image, ImageOps

from backend.model.errors import GarmentImageMissingError, GenerationFailedError
from backend.model.generation import GeneratedImage, ReferenceImage

_MAX_SOURCE_PIXELS = 40_000_000  # antes de decodificar: protege contra "bombas" de descompresión

# Proporciones que aceptan los modelos de imagen de Gemini (ancho:alto).
_ASPECT_RATIOS = ((1, 1), (3, 2), (2, 3), (3, 4), (4, 3), (4, 5), (5, 4), (9, 16), (16, 9), (21, 9))


def flatten_to_rgb(image: Image.Image) -> Image.Image:
    """Convierte a RGB; la transparencia se rellena con blanco (fondo de catálogo)."""
    has_alpha = image.mode in ("RGBA", "LA", "PA") or (
        image.mode == "P" and "transparency" in image.info
    )
    if not has_alpha:
        return image.convert("RGB")
    rgba = image.convert("RGBA")
    background = Image.new("RGB", rgba.size, (255, 255, 255))
    background.paste(rgba, mask=rgba.getchannel("A"))
    return background


def _decode(raw: bytes) -> Image.Image:
    with Image.open(io.BytesIO(raw)) as probe:
        width, height = probe.size  # solo cabecera
        if width * height > _MAX_SOURCE_PIXELS:
            raise ValueError("imagen con demasiados píxeles")
    with Image.open(io.BytesIO(raw)) as decoded:
        decoded.load()
        return flatten_to_rgb(ImageOps.exif_transpose(decoded))


def _encode_jpeg(image: Image.Image, quality: int) -> bytes:
    out = io.BytesIO()
    image.save(out, format="JPEG", quality=quality, optimize=True)
    return out.getvalue()


def reference_image_from(raw: bytes, *, max_side: int, quality: int = 90) -> ReferenceImage:
    """Imagen que se envía a la IA: validada, sin metadatos, reducida y en JPEG."""
    try:
        image = _decode(raw)
    except Exception as exc:  # corrupta, formato raro o demasiado grande
        raise GarmentImageMissingError() from exc
    image.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    return ReferenceImage(data=_encode_jpeg(image, quality), media_type="image/jpeg")


def make_thumbnail(raw: bytes, *, max_side: int) -> bytes:
    return reference_image_from(raw, max_side=max_side, quality=82).data


def normalize_output(image: GeneratedImage) -> GeneratedImage:
    """Verifica que lo que devolvió la IA sea una imagen real y la deja en JPEG."""
    try:
        decoded = _decode(image.data)
    except Exception as exc:
        raise GenerationFailedError(
            "La IA devolvió una imagen inválida.", code="provider_bad_image"
        ) from exc
    return GeneratedImage(data=_encode_jpeg(decoded, 90), media_type="image/jpeg")


def nearest_aspect_ratio(width: int, height: int) -> str:
    """La proporción soportada más parecida a la de la foto (por ejemplo ``"3:4"``)."""
    target = math.log(width / height)
    w, h = min(_ASPECT_RATIOS, key=lambda r: abs(math.log(r[0] / r[1]) - target))
    return f"{w}:{h}"
