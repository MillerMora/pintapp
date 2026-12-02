"""Prepara el pedido para la IA: baja las imágenes de las prendas y arma el prompt."""

import asyncio

from backend.model.errors import GarmentImageMissingError
from backend.model.generation import GenerationInput, GenerationRequest, TryOnItem
from backend.port.inventory import InventoryRepository
from backend.service.images import nearest_aspect_ratio, reference_image_from
from backend.service.prompts import build_prompt


class TryOnPreparer:
    def __init__(self, inventory: InventoryRepository, *, ai_input_max_side_px: int) -> None:
        self._inventory = inventory
        self._max_side = ai_input_max_side_px

    async def prepare(self, data: GenerationInput) -> GenerationRequest:
        person = await asyncio.to_thread(
            reference_image_from, data.photo.data, max_side=self._max_side
        )
        items: list[TryOnItem] = []
        for item in data.items:  # ya vienen ordenadas por capa
            stored = await self._inventory.get_garment_image(item.garment.id)
            if stored is None or not stored.data:
                raise GarmentImageMissingError(garment_id=item.garment.id)
            try:
                image = await asyncio.to_thread(
                    reference_image_from, stored.data, max_side=self._max_side
                )
            except GarmentImageMissingError as exc:
                raise GarmentImageMissingError(garment_id=item.garment.id) from exc
            items.append(TryOnItem(garment=item.garment, zone=item.zone, image=image))

        prompt = build_prompt(tuple(items))
        return GenerationRequest(
            person=person,
            items=tuple(items),
            prompt=prompt.text,
            scenario=prompt.scenario.value,
            aspect_ratio=nearest_aspect_ratio(data.photo.width, data.photo.height),
        )
