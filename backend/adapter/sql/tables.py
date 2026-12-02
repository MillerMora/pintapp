"""Definición (solo de lectura) de las tablas de la BD que PintApp consulta.

Es el ÚNICO lugar que conoce los nombres de tablas y columnas de la base de datos de la
tienda (ver ``CREATE.sql``). Si el esquema cambia, o si un motor exige otros nombres
(por ejemplo, palabras reservadas en Oracle), se ajusta aquí y nada más.

Solo se declaran las columnas que PintApp usa; no hace falta (ni conviene) declarar las
tablas de usuarios, carritos o facturación.
"""

from sqlalchemy import Boolean, Column, Integer, LargeBinary, MetaData, String, Table

metadata = MetaData()

imagen = Table(
    "imagen",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("tipo", String(50)),
    Column("img", LargeBinary),
)

categoria = Table(
    "categoria",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("nombre_categoria", String(100)),
)

prenda = Table(
    "prenda",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("imagen_id", Integer),
    Column("title", String(100)),
    Column("size", String(10)),
    Column("des", String(150)),
    Column("color", String(50)),
    Column("precio", Integer),
    Column("estado", Boolean),  # TRUE = disponible (se interpreta como "hay en stock")
)

categoria_prenda = Table(
    "categoria_prenda",
    metadata,
    Column("prenda_id", Integer, primary_key=True),
    Column("categoria_id", Integer, primary_key=True),
)
