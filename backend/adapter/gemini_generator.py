"""Generador de imágenes con Gemini ("Nano Banana"), usando la Interactions API del SDK
oficial ``google-genai``.

Envía en una sola petición: el prompt (texto), la foto del cliente y las imágenes de las
prendas, en ese orden, y recibe la imagen resultante. Todo corre con ``store=False``: Google
no guarda la conversación en su servidor.

IMPORTANTE (verificado en la documentación de precios de Google): los modelos de imagen de
la API de Gemini NO tienen capa gratuita; se necesita una clave de un proyecto con
facturación activa. En la capa gratuita, además, Google usa el contenido para mejorar sus
productos; en la de pago, no.
"""

import base64
import logging
from typing import Any

from google import genai
from google.genai import types

from backend.model.errors import GenerationFailedError
from backend.model.generation import GeneratedImage, GenerationRequest
from backend.port.image_generator import ImageGenerator

logger = logging.getLogger(__name__)

_BLOCK_HINTS = ("safety", "blocked", "prohibited", "policy")


def _mro_names(exc: BaseException) -> set[str]:
    return {cls.__name__ for cls in type(exc).__mro__}


def classify_error(exc: Exception) -> GenerationFailedError:
    """Traduce un error del SDK a uno del dominio, con un mensaje seguro para el cliente.

    No se importan las clases de error del SDK (viven en un módulo privado que puede
    cambiar): se reconocen por su nombre y por el atributo ``status_code``.
    """
    names = _mro_names(exc)
    status = getattr(exc, "status_code", None)
    detail = str(getattr(exc, "message", exc))[:300]

    if "APITimeoutError" in names:
        return GenerationFailedError(
            "El servicio de IA no responde en este momento. Intenta de nuevo.",
            code="provider_timeout",
        )
    if "APIConnectionError" in names:
        logger.warning("Sin conexión con Gemini: %s", detail)
        return GenerationFailedError(
            "No hay conexión con el servicio de IA. Intenta de nuevo.", code="provider_unavailable"
        )
    if status == 429:
        logger.warning(
            "Gemini respondió 429 (cuota o límite de tasa): %s. Si el mensaje dice 'limit: 0', "
            "la clave no tiene facturación activa: los modelos de imagen no tienen capa gratuita.",
            detail,
        )
        return GenerationFailedError(
            "El servicio de IA está muy ocupado. Intenta de nuevo en unos segundos.",
            code="provider_rate_limited",
        )
    if status in (401, 403):
        logger.error("Gemini rechazó la clave o los permisos (HTTP %s): %s", status, detail)
        return GenerationFailedError(
            "El servicio de IA no está disponible por un problema de configuración.",
            code="provider_auth",
            retryable=False,
        )
    if status in (400, 404, 422):
        logger.error("Gemini rechazó la petición (HTTP %s): %s", status, detail)
        return GenerationFailedError(
            "La IA no pudo procesar estas imágenes. Prueba con otra foto o con otras prendas.",
            code="provider_rejected",
            retryable=False,
        )
    if isinstance(status, int) and status >= 500:
        logger.warning("Gemini no disponible (HTTP %s): %s", status, detail)
        return GenerationFailedError(
            "El servicio de IA no responde en este momento. Intenta de nuevo.",
            code="provider_unavailable",
        )
    logger.exception("Error inesperado llamando a Gemini", exc_info=exc)
    return GenerationFailedError(code="provider_error")


class GeminiImageGenerator(ImageGenerator):
    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        image_size: str,
        thinking_level: str | None,
        request_timeout_seconds: float,
        http_attempts: int,
        base_url: str | None = None,
    ) -> None:
        options: dict[str, Any] = {
            "timeout": int(request_timeout_seconds * 1000),  # el SDK pide milisegundos
            "retry_options": types.HttpRetryOptions(attempts=http_attempts),
        }
        if base_url:
            options["base_url"] = base_url
        self._client = genai.Client(api_key=api_key, http_options=types.HttpOptions(**options))
        self._model = model
        self._image_size = image_size
        self._thinking_level = thinking_level

    async def generate(self, request: GenerationRequest) -> GeneratedImage:
        # Orden: texto, persona (image 1) y prendas (image 2..N) en el orden del prompt.
        content: list[dict[str, Any]] = [{"type": "text", "text": request.prompt}]
        for ref in (request.person, *(item.image for item in request.items)):
            content.append(
                {
                    "type": "image",
                    "data": base64.b64encode(ref.data).decode("ascii"),
                    "mime_type": ref.media_type,
                }
            )

        params: dict[str, Any] = {
            "model": self._model,
            "input": content,
            "response_format": {
                "type": "image",
                "mime_type": "image/jpeg",
                "aspect_ratio": request.aspect_ratio,
                "image_size": self._image_size,
            },
            "store": False,
        }
        if self._thinking_level:
            params["generation_config"] = {"thinking_level": self._thinking_level}

        try:
            interaction = await self._client.aio.interactions.create(**params)
        except Exception as exc:
            raise classify_error(exc) from exc
        return self._extract_image(interaction)

    @staticmethod
    def _extract_image(interaction: Any) -> GeneratedImage:
        status = getattr(getattr(interaction, "status", None), "value", getattr(interaction, "status", None))
        errors = getattr(interaction, "errors", None)
        if status not in (None, "completed"):
            logger.warning("Gemini terminó con estado %s: %s", status, str(errors)[:300])
            if any(hint in str(errors).lower() for hint in _BLOCK_HINTS):
                raise GenerationFailedError(
                    "La IA no pudo generar esta combinación. Prueba con otra foto o con otras prendas.",
                    code="provider_blocked",
                    retryable=False,
                )
            raise GenerationFailedError(code="provider_failed")

        image = getattr(interaction, "output_image", None)
        data = getattr(image, "data", None) if image is not None else None
        if not data:
            text = str(getattr(interaction, "output_text", "") or "")[:200]
            logger.warning("Gemini no devolvió imagen. Texto recibido: %r", text)
            raise GenerationFailedError(
                "La IA no devolvió una imagen. Intenta de nuevo.", code="provider_no_image"
            )
        try:
            raw = base64.b64decode(data)
        except ValueError as exc:
            raise GenerationFailedError(
                "La IA devolvió una imagen inválida.", code="provider_bad_image"
            ) from exc
        return GeneratedImage(data=raw, media_type=getattr(image, "mime_type", None) or "image/jpeg")

    async def aclose(self) -> None:
        close = getattr(self._client.aio, "aclose", None)
        if close is not None:
            await close()
