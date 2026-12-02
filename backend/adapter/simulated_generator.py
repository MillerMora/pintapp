"""Generador de imágenes SIMULADO.

No usa IA: espera unos segundos (como lo haría una IA real), puede fallar a propósito
y devuelve la foto del cliente con rectángulos de color de cada prenda sobre su zona
del cuerpo y una franja que dice "SIMULACION". Sirve para probar todo el flujo
(cola, progreso, fallos, reintentos) antes de elegir un proveedor real.
"""

import asyncio
import io
import random

from PIL import Image, ImageDraw, ImageFont

from backend.model.enums import BodyZone
from backend.model.errors import GenerationFailedError
from backend.model.generation import GeneratedImage, GenerationRequest
from backend.port.image_generator import ImageGenerator

# Cajas aproximadas (x0, y0, x1, y1) como fracción del ancho y alto de la foto.
_ZONE_BOXES: dict[BodyZone, tuple[float, float, float, float]] = {
    BodyZone.HEAD: (0.38, 0.02, 0.62, 0.12),
    BodyZone.FACE: (0.40, 0.10, 0.60, 0.16),
    BodyZone.EARS: (0.33, 0.13, 0.67, 0.19),
    BodyZone.NECK: (0.42, 0.19, 0.58, 0.25),
    BodyZone.UPPER_INNER: (0.28, 0.20, 0.72, 0.50),
    BodyZone.UPPER_OUTER: (0.24, 0.19, 0.76, 0.55),
    BodyZone.FULL_BODY: (0.28, 0.20, 0.72, 0.82),
    BodyZone.LOWER: (0.32, 0.50, 0.68, 0.84),
    BodyZone.WAIST: (0.30, 0.48, 0.70, 0.52),
    BodyZone.WRIST: (0.18, 0.46, 0.28, 0.52),
    BodyZone.HANDS: (0.72, 0.50, 0.82, 0.56),
    BodyZone.FEET: (0.30, 0.85, 0.70, 0.91),
}


def _average_color(raw: bytes) -> tuple[int, int, int]:
    """Color promedio de la imagen real de la prenda (para pintar el rectángulo simulado)."""
    with Image.open(io.BytesIO(raw)) as img:
        r, g, b = img.convert("RGB").resize((1, 1), Image.Resampling.BOX).getpixel((0, 0))
    return r, g, b


class SimulatedImageGenerator(ImageGenerator):
    def __init__(
        self,
        *,
        min_seconds: float,
        max_seconds: float,
        failure_rate: float,
        rng: random.Random | None = None,
    ) -> None:
        self._min = min_seconds
        self._max = max_seconds
        self._failure_rate = failure_rate
        self._rng = rng or random.Random()  # noqa: S311 - simulación, no es seguridad

    async def generate(self, request: GenerationRequest) -> GeneratedImage:
        await asyncio.sleep(self._rng.uniform(self._min, self._max))
        if self._rng.random() < self._failure_rate:
            raise GenerationFailedError("No se pudo generar la imagen (fallo simulado).")
        image = await asyncio.to_thread(self._render, request)
        return GeneratedImage(data=image, media_type="image/jpeg")

    @staticmethod
    def _render(request: GenerationRequest) -> bytes:
        with Image.open(io.BytesIO(request.person.data)) as photo:
            base = photo.convert("RGBA")
        width, height = base.size

        overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        for item in request.items:  # ya vienen ordenados por capa
            x0, y0, x1, y1 = _ZONE_BOXES[item.zone]
            red, green, blue = _average_color(item.image.data)
            draw.rounded_rectangle(
                (x0 * width, y0 * height, x1 * width, y1 * height),
                radius=max(6, width // 40),
                fill=(red, green, blue, 150),
                outline=(255, 255, 255, 210),
                width=max(2, width // 300),
            )
        composed = Image.alpha_composite(base, overlay)

        font = ImageFont.load_default(size=max(12, width // 30))
        label = "SIMULACION - " + ", ".join(i.garment.name for i in request.items)
        bar_height = max(28, height // 18)
        bar = Image.new("RGBA", (width, bar_height), (0, 0, 0, 170))
        ImageDraw.Draw(bar).text((10, bar_height // 4), label, fill=(255, 255, 255, 255), font=font)
        composed.alpha_composite(bar, dest=(0, height - bar_height))

        out = io.BytesIO()
        composed.convert("RGB").save(out, format="JPEG", quality=90)
        return out.getvalue()
