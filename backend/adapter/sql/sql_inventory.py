"""Inventario real: lee las tablas de la tienda con SQLAlchemy Core.

Solo ejecuta SELECT (se puede conectar con un usuario de solo lectura). Cada consulta
corre en un hilo para no bloquear el servidor.
"""

import asyncio
import logging
from collections import defaultdict
from collections.abc import Callable
from typing import Any

from sqlalchemy import Engine, Row, and_, distinct, exists, func, select, text
from sqlalchemy.exc import SQLAlchemyError

from backend.adapter.sql.tables import categoria, categoria_prenda, imagen, prenda
from backend.model.catalog import Category, Garment, StoredImage
from backend.model.errors import InventoryUnavailableError
from backend.model.text import normalize_text
from backend.port.inventory import GarmentFilter, GarmentPage, InventoryRepository

logger = logging.getLogger(__name__)

_GARMENT_COLUMNS = (
    prenda.c.id,
    prenda.c.title,
    prenda.c.des,
    prenda.c.size,
    prenda.c.color,
    prenda.c.precio,
    prenda.c.estado,
)


class SqlInventory(InventoryRepository):
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    # ---------- API del puerto ----------
    async def list_categories(self) -> list[Category]:
        def query() -> list[Category]:
            stmt = (
                select(categoria.c.nombre_categoria, func.count(distinct(prenda.c.id)))
                .select_from(
                    categoria.join(categoria_prenda, categoria_prenda.c.categoria_id == categoria.c.id)
                    .join(prenda, prenda.c.id == categoria_prenda.c.prenda_id)
                )
                .where(prenda.c.estado.is_(True))
                .group_by(categoria.c.id, categoria.c.nombre_categoria)
                .order_by(categoria.c.nombre_categoria)
            )
            with self._engine.connect() as conn:
                return [Category(name=name, garment_count=count) for name, count in conn.execute(stmt)]

        return await self._run(query)

    async def list_garments(self, flt: GarmentFilter, *, limit: int, offset: int) -> GarmentPage:
        def query() -> GarmentPage:
            with self._engine.connect() as conn:
                conditions = self._conditions(conn, flt)
                total = conn.execute(
                    select(func.count(distinct(prenda.c.id))).where(*conditions)
                ).scalar_one()
                rows = conn.execute(
                    select(*_GARMENT_COLUMNS)
                    .where(*conditions)
                    .order_by(prenda.c.id)
                    .limit(limit)
                    .offset(offset)
                ).all()
                names = self._category_names(conn, [row.id for row in rows])
            return GarmentPage(
                items=tuple(self._to_garment(row, names.get(row.id, ())) for row in rows),
                total=int(total),
            )

        return await self._run(query)

    async def get_garment(self, garment_id: int) -> Garment | None:
        def query() -> Garment | None:
            with self._engine.connect() as conn:
                row = conn.execute(
                    select(*_GARMENT_COLUMNS).where(prenda.c.id == garment_id)
                ).first()
                if row is None:
                    return None
                names = self._category_names(conn, [row.id])
            return self._to_garment(row, names.get(row.id, ()))

        return await self._run(query)

    async def get_garment_image(self, garment_id: int) -> StoredImage | None:
        def query() -> StoredImage | None:
            stmt = (
                select(imagen.c.img, imagen.c.tipo)
                .select_from(prenda.join(imagen, imagen.c.id == prenda.c.imagen_id))
                .where(prenda.c.id == garment_id)
            )
            with self._engine.connect() as conn:
                row = conn.execute(stmt).first()
            if row is None or row.img is None:
                return None
            return StoredImage(data=bytes(row.img), declared_type=row.tipo)

        return await self._run(query)

    async def check_connection(self) -> bool:
        def query() -> bool:
            with self._engine.connect() as conn:
                conn.execute(text("SELECT 1" if self._engine.dialect.name != "oracle"
                                  else "SELECT 1 FROM DUAL"))
            return True

        try:
            return await asyncio.to_thread(query)
        except Exception:
            logger.warning("No hay conexión con la base de datos", exc_info=True)
            return False

    async def aclose(self) -> None:
        await asyncio.to_thread(self._engine.dispose)

    # ---------- internos ----------
    async def _run[T](self, fn: Callable[[], T]) -> T:
        try:
            return await asyncio.to_thread(fn)
        except SQLAlchemyError as exc:
            # Detalles solo al log (pueden incluir nombres de tablas o del servidor).
            logger.warning("Fallo consultando la base de datos: %s", type(exc).__name__, exc_info=True)
            raise InventoryUnavailableError() from exc

    def _conditions(self, conn: Any, flt: GarmentFilter) -> list[Any]:
        conditions: list[Any] = []
        if flt.in_stock_only:
            conditions.append(prenda.c.estado.is_(True))
        if flt.size:
            conditions.append(func.lower(prenda.c.size) == flt.size.strip().lower())
        if flt.color:
            conditions.append(func.lower(prenda.c.color) == flt.color.strip().lower())
        if flt.category:
            # "Camisas", "camisas" y "CAMISAS" (con o sin tildes) son la misma categoría.
            wanted = normalize_text(flt.category)
            ids = [
                row.id
                for row in conn.execute(select(categoria.c.id, categoria.c.nombre_categoria))
                if normalize_text(row.nombre_categoria) == wanted
            ]
            conditions.append(
                exists().where(
                    and_(
                        categoria_prenda.c.prenda_id == prenda.c.id,
                        categoria_prenda.c.categoria_id.in_(ids or [-1]),
                    )
                )
            )
        return conditions

    @staticmethod
    def _category_names(conn: Any, garment_ids: list[int]) -> dict[int, tuple[str, ...]]:
        if not garment_ids:
            return {}
        rows = conn.execute(
            select(categoria_prenda.c.prenda_id, categoria.c.nombre_categoria)
            .select_from(
                categoria_prenda.join(categoria, categoria.c.id == categoria_prenda.c.categoria_id)
            )
            .where(categoria_prenda.c.prenda_id.in_(garment_ids))
            .order_by(categoria.c.id)
        )
        grouped: dict[int, list[str]] = defaultdict(list)
        for garment_id, name in rows:
            grouped[garment_id].append(name)
        return {key: tuple(values) for key, values in grouped.items()}

    @staticmethod
    def _to_garment(row: Row[Any], categories: tuple[str, ...]) -> Garment:
        return Garment(
            id=row.id,
            name=row.title or "",
            description=row.des or "",
            size=row.size or "",
            color=row.color or "",
            price=int(row.precio or 0),
            available=bool(row.estado),
            categories=categories,
        )
