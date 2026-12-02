"""Puerto del generador de imágenes (la IA que "viste" a la persona).

Para usar otro proveedor (OpenAI, Meta, etc.) se escribe un adaptador que implemente esta
interfaz y se registra en ``container.py``: el resto del backend no cambia.
"""

from abc import ABC, abstractmethod

from backend.model.generation import GeneratedImage, GenerationRequest


class ImageGenerator(ABC):
    @abstractmethod
    async def generate(self, request: GenerationRequest) -> GeneratedImage:
        """Devuelve la foto del cliente con las prendas puestas.

        Debe lanzar ``GenerationFailedError`` (con un mensaje seguro en español y, si
        aplica, ``retryable=False``) si no puede producir la imagen. El tiempo máximo lo
        controla el servicio de generación, no el adaptador.
        """

    async def aclose(self) -> None:
        """Libera conexiones al apagar la app."""
        return None
