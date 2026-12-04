# pintapp

## Descripción

# Frontend

# Backend

API HTTP del probador virtual de ropa. El backend recibe la foto del cliente, consulta el catálogo y las
existencias en la **base de datos de la tienda** y le pide a una **IA generadora de imágenes (Gemini)** que
genere al cliente con las prendas elegidas puestas.

Las dos piezas externas (base de datos e IA) están detrás de interfaces: cambiar de motor de base de datos o de
proveedor de IA no obliga a tocar el resto del backend.

> **⚠️ Antes de usar Gemini: costo y privacidad.** En la página oficial de precios
> (<https://ai.google.dev/gemini-api/docs/pricing>) los modelos de generación de imágenes figuran **sin capa
> gratuita** en la API, y las fuentes que revisé indican lo mismo para `gemini-nano-banana-2.1`. La clave debe ser
> de un proyecto con **facturación activa** y cada imagen cuesta centavos de dólar (verifica el precio vigente).
> Además, en la capa gratuita Google puede usar el contenido enviado para mejorar sus productos; en la de pago no.
> Para desarrollar sin gastar usa `PINTAPP_GENERATOR_PROVIDER=simulated` (ver más abajo).

## Tecnologías

| Pieza | Para qué |
|---|---|
| Python 3.14 | Lenguaje (fijado en `.python-version`; el repo del frontend también usa 3.14) |
| FastAPI + Uvicorn | API HTTP asíncrona, validación automática y documentación en `/docs` |
| Pydantic / pydantic-settings | Validación de datos y configuración por variables de entorno (los secretos son `SecretStr`) |
| Pillow | Validación y procesamiento seguro de la foto del cliente y de las imágenes de las prendas |
| SQLAlchemy 2 (Core) | Consultas independientes del motor de base de datos |
| PyMySQL, psycopg, oracledb, pymssql, ibm-db | Un driver por motor, todos instalados: cambiar de motor es cambiar una variable |
| google-genai | SDK oficial de Google para llamar a Gemini |

## Instalación y ejecución

El backend requiere **Python 3.14 o superior**. Ejecuta los comandos desde la **raíz
del repositorio**.

**Windows (PowerShell):**

```powershell
py -3.14 -m venv backend\.venv
.\backend\.venv\Scripts\python.exe -m pip install --upgrade pip
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

**Linux:**

```bash
python3.14 -m venv backend/.venv
source backend/.venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r backend/requirements.txt
```

Configura `backend/.env` con los datos obligatorios de la base de datos y la clave de
la IA. Si el archivo aún no existe, créalo desde la plantilla:

```powershell
Copy-Item backend\.env.example backend\.env
```

```bash
cp backend/.env.example backend/.env
```

Edita `backend/.env` y define `PINTAPP_DB_USER`, `PINTAPP_DB_PASSWORD` y
`PINTAPP_GEMINI_API_KEY`. Para iniciar el servidor en `http://127.0.0.1:8000/`:

```powershell
.\backend\.venv\Scripts\python.exe -m backend.main
```

```bash
python -m backend.main
```

Con el servidor en marcha, la documentación interactiva de todos los endpoints queda en
`http://127.0.0.1:8000/docs` (solo con `PINTAPP_ENVIRONMENT=development`), y `GET /health` indica si la base de
datos responde. Para desarrollo con reinicio automático: `PINTAPP_RELOAD=true`.

**Desarrollar sin gastar en la IA:** con `PINTAPP_GENERATOR_PROVIDER=simulated` no se llama a Gemini; el backend
devuelve la foto con un rectángulo del color de cada prenda sobre su zona del cuerpo y la leyenda "SIMULACION".
Sirve para probar la pantalla de carga, los errores y los reintentos (`PINTAPP_SIM_FAILURE_RATE=0.3` hace fallar
el 30 % de las generaciones).

Si usas `uv`, el equivalente es `uv sync --project backend` y `uv run --project backend python -m backend.main`.

### Cliente de escritorio

El frontend requiere **Python 3.14** y estas dependencias, fijadas en el
[`requirements.txt`](./requirements.txt):

| Paquete | Versión | Uso |
|---|---:|---|
| Pillow | 12.3.0 | Mostrar y preparar imágenes |
| MediaPipe | 1.2.3 | Detección de pose |
| opencv-contrib-python | 5.1.0.95 | Acceso a la cámara y procesamiento de video |
| CustomTkinter | 6.0.0 | Controles de la interfaz |

Ejecuta los comandos desde la **raíz del repositorio**. Usa Python 3.14 en ambos
sistemas y deja el backend iniciado en otra terminal antes de abrir el cliente.

**Windows (PowerShell):**

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m frontend.main
```

**Linux:**

```bash
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m frontend.main
```

En Debian/Ubuntu, instala Tkinter si no está disponible:

```bash
sudo apt update
sudo apt install python3-tk
```

El paquete de Tkinter debe corresponder a la versión de Python usada por el entorno
virtual. Puedes comprobar su disponibilidad con `python -m tkinter`.

El cliente se conecta a `http://127.0.0.1:8000` por defecto. Para otro host, define
`PINTAPP_API_URL` antes de iniciarlo. Al abrirse, crea una sesión y solicita el consentimiento para usar la foto;
el catálogo requiere que la base de datos configurada en el backend esté disponible.

## Estructura

```
backend/
├── main.py                  # Arranca Uvicorn
├── app.py                   # Fábrica de la app FastAPI + middlewares de seguridad
├── container.py             # Ensamblado: aquí se elige qué implementación usa cada puerto
├── config.py                # Settings (variables PINTAPP_*)
├── controller/              # Capa HTTP: routers, contratos JSON (schemas), errores, dependencias
├── service/                 # Lógica de negocio
│   ├── session_service.py   #   sesión temporal del cliente
│   ├── photo.py             #   validación y procesamiento de la foto
│   ├── catalog_service.py   #   catálogo + miniaturas con caché
│   ├── fitting_service.py   #   probador: una prenda por zona y capas válidas
│   ├── body_zones.py        #   zonas del cuerpo, orden de capas y conflictos
│   ├── prompts.py           #   prompts en inglés según lo seleccionado
│   ├── try_on.py            #   arma el pedido para la IA (imágenes + prompt)
│   ├── images.py            #   utilidades de imagen (Pillow)
│   └── generation_service.py#   cola, tiempo máximo, reintentos
├── model/                   # Entidades y errores del dominio (Python puro, sin HTTP)
├── port/                    # Interfaces: InventoryRepository, ImageGenerator, SessionStore, JobStore
├── adapter/
│   ├── sql/                 #   BASE DE DATOS: engine.py (motor por variables), tables.py (esquema), sql_inventory.py
│   ├── gemini_generator.py  #   IA: Gemini
│   ├── simulated_generator.py   # IA simulada (desarrollo)
│   └── memory_stores.py     #   sesiones y trabajos en memoria
├── data/category_zones.json # categorías de la BD -> zona del cuerpo (editable)
├── .env.example
└── pyproject.toml / uv.lock / requirements.txt / .python-version
```

La regla de dependencias es `controller → service → port ← adapter`: los servicios nunca importan FastAPI ni un
adaptador concreto.

## Cómo funciona

### Flujo del cliente

Toda petición del cliente, salvo consultar los términos y crear la sesión, lleva el encabezado `X-Session-Token`.

| Paso del caso de uso | Endpoint |
|---|---|
| Consulta el aviso de términos (opcional: también se entrega al crear la sesión) | `GET /api/v1/terms` |
| Toca la pantalla: crea sesión temporal y entrega el token y el aviso de términos | `POST /api/v1/sessions` |
| Consulta el estado de la sesión para resincronizar el frontend (por ejemplo, al recargar la pantalla) | `GET /api/v1/sessions/me` |
| Acepta el aviso (si rechaza, la sesión se cierra sin guardar nada) | `PUT /api/v1/sessions/me/consent` `{"accepted": true}` |
| Toma su foto (cuerpo crudo JPEG/PNG/WebP) | `PUT /api/v1/sessions/me/photo` |
| Consulta categorías y prendas, con filtros de categoría, talla y color | `GET /api/v1/catalog/categories`, `GET /api/v1/catalog/garments?category=&size=&color=` |
| Consulta el detalle de una prenda | `GET /api/v1/catalog/garments/{garment_id}` |
| Ve la imagen de una prenda (miniatura sacada de la BD) | `GET /api/v1/catalog/garments/{garment_id}/image` |
| Consulta las prendas que ya están en el probador | `GET /api/v1/sessions/me/fitting` |
| Selecciona una prenda (agregar al probador) | `POST /api/v1/sessions/me/fitting` `{"garment_id": 5, "replace": false}` |
| Quita una prenda | `DELETE /api/v1/sessions/me/fitting/{garment_id}` |
| Presiona "finalizar" | `POST /api/v1/sessions/me/generations` |
| Pantalla de carga (consultar cada 1–2 s) | `GET /api/v1/sessions/me/generations/{job_id}` |
| Muestra el resultado | `GET /api/v1/sessions/me/generations/{job_id}/image` |
| Falla o tiempo agotado: reintentar | `POST /api/v1/sessions/me/generations/{job_id}/retry` |
| Termina la sesión (borra todo) | `DELETE /api/v1/sessions/me` |

`GET /health` permite comprobar el estado del servicio y de la base de datos.

### Sesión

- El token es aleatorio (`secrets.token_urlsafe(32)`) y vive **solo en memoria**.
- Expira por inactividad (10 min) y por vida máxima (30 min); una tarea en segundo plano limpia las vencidas.
- Cerrar o expirar una sesión borra la foto, las prendas y las imágenes generadas, y cancela la generación en curso.
- La foto no se acepta sin consentimiento previo.

### Foto del cliente

La foto es entrada no confiable. Se valida el **formato real** (no el que declara el cliente), se limitan bytes y
píxeles **antes** de decodificar, se corrige la orientación, se eliminan metadatos (EXIF/GPS) y se recomprime a
JPEG. Si no es válida responde `422 invalid_photo` con `details.reason` (`empty`, `unsupported_format`,
`too_many_pixels`, `too_small`, `animated`, `unreadable`) y el cliente puede volver a tomarla sin perder la sesión.

### Probador, zonas y capas

Cada prenda se asigna a una zona del cuerpo según el **nombre de sus categorías** (archivo
`data/category_zones.json`, sin distinguir mayúsculas ni tildes). Si una prenda tiene varias categorías, decide la
primera que el mapa reconoce. Si la tienda usa otros nombres de categoría, se agregan en ese archivo, sin tocar código.

| Zona | Ejemplos | Capa (de adentro hacia afuera) |
|---|---|---|
| `full_body` | vestido, enterizo | 1 |
| `lower` | pantalón, falda, short | 2 |
| `upper_inner` | camisa, camiseta, buzo | 3 |
| `waist` | cinturón | 4 |
| `upper_outer` | chaqueta, abrigo | 5 |
| `feet` | zapatos, tenis, botas | 6 |
| `hands`, `wrist`, `neck`, `ears`, `face`, `head` | anillo/guantes, reloj, collar/bufanda, aretes, gafas, gorra | 7–12 |

Reglas:

- **Una prenda por zona**: no se pueden elegir dos pantalones ni dos abrigos.
- **Orden lógico de capas**: el orden lo fija el sistema, no el cliente, así que el abrigo siempre queda sobre la
  camiseta y los accesorios al final.
- **Vestidos y enterizos** ocupan la parte superior e inferior: no se combinan con camisa ni pantalón (sí con
  chaqueta y accesorios).
- Si la zona está ocupada o es incompatible responde `409 zone_occupied` con `details.blocked_by`; repetir con
  `"replace": true` cambia las prendas que estorban.
- Solo se agregan prendas **disponibles** (`409 garment_out_of_stock`) y de categorías reconocidas
  (`422 unsupported_category`). Máximo `PINTAPP_GENERATION_MAX_ITEMS` prendas (8 por defecto).

### Generación de la imagen

Al presionar "finalizar" se valida (consentimiento, foto, al menos una prenda, un solo trabajo activo por sesión) y
se encola. Luego un worker:

1. Lee de la BD la imagen de cada prenda elegida y la prepara (valida, reduce a 1024 px, JPEG).
2. Arma el **prompt** según lo seleccionado (ver abajo) y la proporción de la foto.
3. Envía a la IA, en una sola petición, el prompt, la foto del cliente y las imágenes de las prendas, en ese orden.
4. Verifica que lo devuelto sea una imagen real y la entrega.

Todo con un **tiempo máximo** por generación. Termina en `completed`, `failed` o `timed_out`. Hay un límite de
reintentos por sesión y una cola con tamaño máximo (`503 queue_full` si está llena). El progreso se informa por
**estados y posición en cola**, no como porcentaje: las IA no entregan un porcentaje real.

### Prompts

Están en `service/prompts.py`, **en inglés** (menos tokens), y cambian según lo que el cliente eligió:

| Escenario | Cuándo | Qué le pide a la IA |
|---|---|---|
| `single_clothing` | una sola prenda (camisa, pantalón, zapatos…) | reemplazar solo esa prenda y dejar el resto igual |
| `single_accessory` | un solo accesorio (reloj, collar, gafas…) | agregarlo sin tocar la ropa |
| `outfit` | varias prendas | vestirlas juntas, con el orden de capas, y conservar lo que no se eligió |

Las variables salen de la BD: tipo de prenda (zona), nombre, color, talla y descripción. Como ese texto lo escriben
los vendedores, se limpia (sin saltos de línea ni comillas), se recorta y se marca en el prompt como *dato, no
instrucciones*. No se envía ningún dato personal del cliente, solo su foto.

### Errores

Todos los errores tienen el mismo formato, con un `code` estable para el frontend:

```json
{"error": {"code": "zone_occupied", "message": "Ya hay una prenda que ocupa esa zona del cuerpo.", "details": {"zone": "upper_inner"}}}
```

| Código | HTTP | Significado |
|---|---|---|
| `session_required` / `session_invalid` | 401 | Falta el token / la sesión no existe o expiró |
| `consent_required` | 403 | Falta aceptar los términos |
| `invalid_photo` | 422 | Foto no válida (ver `details.reason`) |
| `photo_too_large` / `request_too_large` | 413 | Foto o petición demasiado grande |
| `garment_not_found` / `garment_image_missing` | 404 | La prenda o su imagen no existe o no se puede leer |
| `garment_out_of_stock` | 409 | La prenda no está disponible |
| `unsupported_category` | 422 | Su categoría no se puede probar |
| `zone_occupied` / `fitting_limit_reached` | 409 | Zona ocupada o incompatible / demasiadas prendas |
| `photo_required` / `fitting_empty` / `generation_in_progress` | 409 | Falta algo antes de finalizar |
| `queue_full` / `inventory_unavailable` / `too_many_sessions` | 503 | Sistema ocupado o base de datos caída |
| `retry_not_allowed` / `retry_limit_reached` | 409 | No se puede reintentar |

Cuando una generación termina en `failed`, el estado trae `error.code`, `error.message` (en español, apto para
mostrar al cliente) y `can_retry`. Códigos posibles: `provider_rate_limited`, `provider_unavailable`,
`provider_timeout` (reintentables); `provider_auth`, `provider_rejected`, `provider_blocked`
(**no** reintentables); `provider_no_image`, `provider_failed`, `provider_bad_image`, `generation_timeout`,
`garment_image_missing`.

### Referencia de endpoints

URL base: `http://127.0.0.1:8000`.

### Convenciones

**Autenticación**

Los endpoints marcados con `Token: Sí` requieren el encabezado `X-Session-Token`. Se obtiene al crear una sesión con `POST /api/v1/sessions`. El token expira después de 10 minutos de inactividad o 30 minutos de vida máxima.

Para simplificar los ejemplos `curl`, se pueden definir estas variables una sola vez:

```bash
BASE="http://127.0.0.1:8000"
API="$BASE/api/v1"
TOKEN="<token_de_sesion>"
JOB_ID="<job_id>"
```

En los ejemplos, `-H "X-Session-Token: $TOKEN"` representa el encabezado de autenticación.

**Formato de las peticiones**

- Body JSON: `Content-Type: application/json`.
- Foto: archivo binario crudo con `Content-Type: image/jpeg`, `image/png` o `image/webp`. No usar `multipart/form-data` ni base64.
- Sin body: no se envía contenido.
- Los parámetros de consulta se agregan a la URL.

**Formato general de error**

Todos los errores siguen esta estructura. `details` solo aparece cuando hay información adicional:

```json
{"error":{"code":"zone_occupied","message":"Descripción del error","details":{}}}
```

El frontend debe identificar los errores mediante `code`, no mediante `message`.

| HTTP | Código | Significado |
|---|---|---|
| 401 | `session_required` | Falta el token de sesión. |
| 401 | `session_invalid` | Token inexistente, expirado o sesión cerrada. |
| 403 | `consent_required` | No se han aceptado los términos. |
| 413 | `request_too_large` | La petición supera el tamaño máximo. |
| 422 | `validation_error` | Los datos enviados no cumplen la validación. |
| 404 | `not_found` | La ruta no existe. |
| 405 | `method_not_allowed` | Método HTTP incorrecto. |
| 500 | `internal_error` | Error interno del servidor. |

**Consumo de imágenes desde el frontend**

Las rutas que devuelven imágenes también requieren `X-Session-Token`. Como una etiqueta `<img>` no permite enviar este encabezado, se debe utilizar `fetch`, convertir la respuesta en un `blob` y asignar su URL mediante `URL.createObjectURL(blob)`.

### Sistema

| Método | Ruta | Token | Descripción |
|---|---|---|---|
| GET | `/health` | No | Comprueba el estado del servicio y de la base de datos. |

**Ejemplo**

```bash
curl "$BASE/health"
```

Respuesta `200`:

```json
{"status":"ok","version":"1.0.0","database":"ok","generator":"gemini"}
```

Responde `503` si la base de datos no está disponible.

### Sesión del cliente

| Método | Ruta | Token | Descripción |
|---|---|---|---|
| GET | `/terms` | No | Consulta la versión y el texto de los términos. |
| POST | `/sessions` | No | Crea una sesión y devuelve el token. |
| GET | `/sessions/me` | Sí | Consulta el estado de la sesión. |
| PUT | `/sessions/me/consent` | Sí | Acepta o rechaza los términos. |
| PUT | `/sessions/me/photo` | Sí | Sube la foto del cliente. |
| DELETE | `/sessions/me` | Sí | Cierra la sesión y elimina sus datos. |

**Crear sesión**

```bash
curl -X POST "$API/sessions"
```

Respuesta `201`:

```json
{"token":"<token>","expires_in_seconds":600,"terms":{"version":"1.1","text":"..."}}
```

Guarda el valor de `token` para las siguientes peticiones. Error específico: `503 too_many_sessions`.

**Consultar sesión**

```bash
curl "$API/sessions/me" -H "X-Session-Token: $TOKEN"
```

Devuelve `expires_in_seconds`, `consent_accepted`, `has_photo`, `fitting_count` y `active_job_id`.

**Aceptar términos**

Body:

```json
{"accepted":true}
```

```bash
curl -X PUT "$API/sessions/me/consent" -H "X-Session-Token: $TOKEN" -H "Content-Type: application/json" -d '{"accepted":true}'
```

- `accepted` es obligatorio y debe ser booleano.
- `true`: acepta los términos y responde `200` con el estado de la sesión.
- `false`: cierra la sesión, elimina sus datos y responde `204`.
- Error específico: `422 validation_error`.

**Subir foto**

```bash
curl -X PUT "$API/sessions/me/photo" -H "X-Session-Token: $TOKEN" -H "Content-Type: image/jpeg" --data-binary @foto.jpg
```

Envía el archivo directamente, sin `multipart/form-data`, JSON ni base64. Requiere haber aceptado los términos.

Reglas principales:

- Formatos permitidos: JPEG, PNG y WebP; no se aceptan imágenes animadas.
- Peso máximo: 8 MB.
- Lado menor mínimo: 480 px; máximo total: 40 millones de píxeles.
- El servidor corrige la orientación, elimina metadatos y guarda la imagen como JPEG, con un máximo de 1536 px por lado.

Errores específicos:

| HTTP | Código | Significado |
|---|---|---|
| 413 | `photo_too_large` | La foto supera el límite permitido. |
| 422 | `invalid_photo` | La foto no es válida. Consultar `details.reason`. |

`details.reason` puede ser `empty`, `unsupported_format`, `too_many_pixels`, `too_small`, `animated` o `unreadable`.

**Cerrar sesión**

```bash
curl -X DELETE "$API/sessions/me" -H "X-Session-Token: $TOKEN"
```

Responde `204`. Elimina la foto, las prendas y las imágenes generadas, y cancela cualquier generación activa.

### Catálogo

Todos los endpoints del catálogo requieren token, pero no necesitan consentimiento ni foto.

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/catalog/categories` | Lista las categorías con prendas disponibles. |
| GET | `/catalog/garments` | Lista prendas y permite aplicar filtros. |
| GET | `/catalog/garments/{garment_id}` | Consulta el detalle de una prenda. |
| GET | `/catalog/garments/{garment_id}/image` | Obtiene la miniatura JPEG de una prenda. |

**Listar categorías**

```bash
curl "$API/catalog/categories" -H "X-Session-Token: $TOKEN"
```

Respuesta `200`:

```json
[{"name":"Camisas","garment_count":12}]
```

**Listar prendas**

Parámetros opcionales:

| Parámetro | Tipo / límite | Descripción |
|---|---|---|
| `category` | Texto, máx. 100 | Categoría de la prenda. |
| `size` | Texto, máx. 10 | Talla. |
| `color` | Texto, máx. 50 | Color. |
| `in_stock` | Booleano | Por defecto `true`; con `false` incluye prendas no disponibles. |
| `limit` | Entero `1..100` | Resultados por página. Por defecto `20`. |
| `offset` | Entero `>= 0` | Resultados que se omiten. Por defecto `0`. |

Ejemplo con filtros:

```bash
curl "$API/catalog/garments?category=Camisas&size=M&color=Azul" -H "X-Session-Token: $TOKEN"
```

Los filtros se combinan. Para consultar la siguiente página, aumenta `offset` según el valor de `limit`.

La respuesta contiene `items`, `total`, `limit` y `offset`. Cada elemento tiene esta estructura:

```json
{"id":5,"name":"Camisa lino","description":"...","size":"M","color":"Azul","price":59900,"in_stock":true,"categories":["Camisas"],"zone":"upper_inner","tryable":true,"image_url":"/api/v1/catalog/garments/5/image"}
```

`price` es un entero. `zone` puede ser `null` y `tryable` será `false` si la prenda no está disponible o no tiene una zona reconocida.

Errores específicos: `422 validation_error` por parámetros inválidos y `503 inventory_unavailable` si la base de datos no responde.

**Consultar detalle o imagen de una prenda**

```bash
curl "$API/catalog/garments/5" -H "X-Session-Token: $TOKEN"
curl "$API/catalog/garments/5/image" -H "X-Session-Token: $TOKEN" --output prenda.jpg
```

El detalle devuelve un objeto `Garment`. La imagen devuelve JPEG binario de máximo 512 px, con caché privada de 5 minutos.

Errores específicos: `404 garment_not_found` al consultar el detalle; `404 garment_image_missing` si no existe o no se puede leer la imagen; `503 inventory_unavailable` si la base de datos no responde.

### Probador

Todos los endpoints del probador requieren token.

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/sessions/me/fitting` | Consulta las prendas seleccionadas. |
| POST | `/sessions/me/fitting` | Agrega una prenda al probador. |
| DELETE | `/sessions/me/fitting/{garment_id}` | Quita una prenda del probador. |

**Reglas**

- Solo se permite una prenda por zona del cuerpo.
- Las zonas disponibles son `head`, `face`, `ears`, `neck`, `upper_inner`, `upper_outer`, `full_body`, `lower`, `waist`, `wrist`, `hands` y `feet`.
- Vestidos y enterizos (`full_body`) no se combinan con camisas (`upper_inner`) ni pantalones (`lower`); sí pueden combinarse con chaquetas y accesorios.
- Solo se agregan prendas disponibles y con categorías reconocidas.
- El máximo es de 8 prendas por generación (`PINTAPP_GENERATION_MAX_ITEMS`).
- El sistema determina el orden de las capas.

**Consultar prendas seleccionadas**

```bash
curl "$API/sessions/me/fitting" -H "X-Session-Token: $TOKEN"
```

Devuelve la lista ordenada de adentro hacia afuera. Cada elemento contiene `garment_id`, `name`, `categories`, `zone`, `size` y `color`.

**Agregar una prenda**

Body:

```json
{"garment_id":5,"replace":false}
```

```bash
curl -X POST "$API/sessions/me/fitting" -H "X-Session-Token: $TOKEN" -H "Content-Type: application/json" -d '{"garment_id":5,"replace":false}'
```

- `garment_id`: entero obligatorio mayor o igual a 1.
- `replace`: booleano opcional; por defecto `false`.
- Si la zona está ocupada, responde `409 zone_occupied`. Para reemplazar las prendas incompatibles, envía `replace: true`.
- Agregar una prenda que ya está seleccionada no genera error.

Respuesta `201`:

```json
{"garment_id":5,"name":"Camisa lino","categories":["Camisas"],"zone":"upper_inner","size":"M","color":"Azul"}
```

Errores específicos:

| HTTP | Código | Significado |
|---|---|---|
| 404 | `garment_not_found` | La prenda no existe. |
| 409 | `garment_out_of_stock` | La prenda no está disponible. |
| 409 | `zone_occupied` | Zona ocupada o combinación incompatible (`details.zone`, `details.blocked_by`). |
| 409 | `fitting_limit_reached` | Se alcanzó el máximo de prendas (`details.max_items`). |
| 422 | `unsupported_category` | La categoría no se puede probar. |
| 422 | `validation_error` | El ID enviado no es válido. |
| 503 | `inventory_unavailable` | La base de datos no responde. |

**Quitar una prenda**

```bash
curl -X DELETE "$API/sessions/me/fitting/5" -H "X-Session-Token: $TOKEN"
```

Responde `204`. Error específico: `404 fitting_item_not_found` si la prenda no está en el probador.

### Generación de imágenes

Todos los endpoints de generación requieren token.

| Método | Ruta | Descripción |
|---|---|---|
| POST | `/sessions/me/generations` | Inicia una generación. |
| GET | `/sessions/me/generations/{job_id}` | Consulta el estado de una generación. |
| GET | `/sessions/me/generations/{job_id}/image` | Obtiene la imagen generada. |
| POST | `/sessions/me/generations/{job_id}/retry` | Reintenta una generación fallida. |

**Estados posibles**

| Estado | Significado |
|---|---|
| `queued` | En cola. |
| `processing` | En proceso. |
| `completed` | Finalizada; la imagen está disponible. |
| `failed` | Falló. |
| `timed_out` | Superó el tiempo máximo. |

**Estructura de `Generation`**

Los endpoints de creación, consulta y reintento devuelven un objeto con esta estructura:

```json
{"job_id":"Xk3f...","status":"queued","attempt":1,"max_attempts":4,"queue_position":1,"elapsed_seconds":2.3,"timeout_seconds":120.0,"can_retry":false,"error":null}
```

`job_id` identifica el trabajo. `queue_position` indica su posición en la cola (`null` si no está en ella). `can_retry` indica si se permite reintentar. Cuando falla, `error` contiene `code` y `message`.

El progreso se informa mediante estados y posición en cola, no mediante porcentajes. El tiempo máximo predeterminado es de 120 segundos y el máximo de intentos es 4.

Cuando una generación falla, `error` incluye un código y un mensaje en español. Los códigos reintentables son `provider_rate_limited`, `provider_unavailable`, `provider_timeout`, `generation_timeout`, `provider_no_image`, `provider_failed`, `provider_bad_image` y `generation_failed`. Los códigos `provider_auth`, `provider_rejected`, `provider_blocked` y `garment_image_missing` no permiten reintentos.

**Crear generación**

```bash
curl -X POST "$API/sessions/me/generations" -H "X-Session-Token: $TOKEN"
```

No recibe body: utiliza la foto y las prendas guardadas en la sesión. Antes de crear el trabajo, valida que:

1. Se hayan aceptado los términos.
2. Exista una foto.
3. Haya al menos una prenda seleccionada.
4. No exista otra generación activa en la sesión.

Responde `202` con un objeto `Generation` en estado `queued`. Guarda el `job_id` para consultar el progreso.

Errores específicos: `409 photo_required`, `409 fitting_empty`, `409 generation_in_progress` y `503 queue_full`.

**Consultar estado**

```bash
curl "$API/sessions/me/generations/$JOB_ID" -H "X-Session-Token: $TOKEN"
```

Consulta cada 1–2 segundos y detén las consultas cuando el estado sea `completed`, `failed` o `timed_out`.

Error específico: `404 job_not_found` si el trabajo no existe o pertenece a otra sesión.

**Obtener imagen generada**

```bash
curl "$API/sessions/me/generations/$JOB_ID/image" -H "X-Session-Token: $TOKEN" --output resultado.jpg
```

Solo está disponible cuando el estado es `completed`. Devuelve JPEG binario con `Cache-Control: no-store`.

Errores específicos: `404 job_not_found` y `409 job_not_ready` si la imagen todavía no está lista (`details.status` indica el estado actual).

**Reintentar generación**

```bash
curl -X POST "$API/sessions/me/generations/$JOB_ID/retry" -H "X-Session-Token: $TOKEN"
```

- Solo se permite cuando el trabajo terminó en `failed` o `timed_out` y `can_retry` es `true`.
- Crea un trabajo nuevo con otro `job_id`; se debe consultar el nuevo identificador.
- El máximo es de 4 intentos por sesión (intento inicial y 3 reintentos).

Responde `202` con un nuevo objeto `Generation`.

Errores específicos: `404 job_not_found`, `409 retry_not_allowed`, `409 retry_limit_reached`, `409 generation_in_progress` y `503 queue_full`.

## Configuración

Variables de entorno con prefijo `PINTAPP_` o archivo `backend/.env` (ver `.env.example`). Las principales:

| Variable | Por defecto | Descripción |
|---|---|---|
| `ENVIRONMENT` | `development` | En `production` se ocultan `/docs` y `/openapi.json` |
| `HOST` / `PORT` | `127.0.0.1` / `8000` | Dirección del servidor |
| `DB_ENGINE` | `mariadb` | `mariadb`, `mysql`, `postgresql`, `sqlite`, `oracle`, `mssql` o `db2` |
| `DB_HOST` / `DB_PORT` / `DB_NAME` | `127.0.0.1` / del motor / `pintapp` | Conexión (en SQLite `DB_NAME` es la ruta del archivo) |
| `DB_USER` / `DB_PASSWORD` | — | Credenciales (se recomienda un usuario de solo lectura) |
| `DB_URL` | — | URL completa de SQLAlchemy; reemplaza a todas las `DB_*` |
| `GENERATOR_PROVIDER` | `gemini` | `gemini` o `simulated` |
| `GEMINI_API_KEY` | — | Clave de Gemini (obligatoria con `gemini`) |
| `GEMINI_MODEL` | `gemini-nano-banana-2.1` | Modelo de imagen |
| `GEMINI_IMAGE_SIZE` | `1K` | `1K`, `2K` o `4K` (más grande = más costo y demora) |
| `GENERATION_TIMEOUT_SECONDS` | `120` | Tiempo máximo total de una generación |
| `GENERATION_WORKERS` / `GENERATION_QUEUE_MAX` | `1` / `20` | Concurrencia y tamaño de la cola |
| `GENERATION_MAX_ITEMS` | `8` | Máximo de prendas por generación (tope 10) |
| `SESSION_IDLE_TTL_SECONDS` | `600` | Inactividad máxima de la sesión |
| `PHOTO_MAX_BYTES` | 8 MB | Tamaño máximo de la foto |

El resto (límites de píxeles, calidad JPEG, miniaturas, reintentos HTTP, CORS, etc.) está en `config.py`. La clave de
la IA y la contraseña de la BD son secretos: nunca aparecen en logs ni en respuestas.

## Base de datos

El backend **solo lee** estas tablas del esquema de la tienda (`CREATE.sql`): `prenda`, `categoria`,
`categoria_prenda` e `imagen`. No usa usuarios, carritos ni facturación, y nunca escribe: conviene conectarlo con un
usuario de solo lectura, por ejemplo:

```sql
-- MariaDB / MySQL (una sentencia por tabla)
CREATE USER 'pintapp_ro'@'%' IDENTIFIED BY '...';
GRANT SELECT ON pintapp.prenda TO 'pintapp_ro'@'%';
GRANT SELECT ON pintapp.categoria TO 'pintapp_ro'@'%';
GRANT SELECT ON pintapp.categoria_prenda TO 'pintapp_ro'@'%';
GRANT SELECT ON pintapp.imagen TO 'pintapp_ro'@'%';
-- PostgreSQL
GRANT SELECT ON prenda, categoria, categoria_prenda, imagen TO pintapp_ro;
```

Cómo se interpretan los datos: `prenda.estado` = hay en stock · cada fila de `prenda` es una talla concreta ·
`prenda.title/des/color/size/precio` alimentan el catálogo y el prompt · `imagen.img` (BLOB) es la imagen que se
muestra y se envía a la IA · las categorías definen la zona del cuerpo (ver arriba).

**Cambiar de motor** es cambiar variables del `.env`, sin instalar nada más (todos los drivers ya vienen en
`requirements.txt`):

| Motor | `PINTAPP_DB_ENGINE` | Driver | Estado de las pruebas |
|---|---|---|---|
| MariaDB | `mariadb` | PyMySQL | ✅ MariaDB 10.11 con el `CREATE.sql` real |
| PostgreSQL | `postgresql` | psycopg 3 | ✅ PostgreSQL 16 |
| SQLite | `sqlite` | (incluido en Python) | ✅ |
| MySQL | `mysql` | PyMySQL | ⚠️ no probado (mismo driver y dialecto que MariaDB) |
| Oracle | `oracle` | oracledb (modo *thin*) | ⚠️ no probado |
| SQL Server | `mssql` | pymssql | ⚠️ no probado |
| IBM Db2 | `db2` | ibm-db + ibm-db-sa | ⚠️ no probado |

Para los motores marcados ⚠️ el motor se crea sin errores, pero no hubo un servidor contra el cual probar consultas.
Los nombres de tablas y columnas viven en **un solo archivo**, `adapter/sql/tables.py`: si un motor exige otros
nombres (por ejemplo, `size` es palabra reservada en Oracle) se ajusta ahí y nada más.

## IA generadora de imágenes

Hoy: Gemini, con el SDK `google-genai` y la *Interactions API*. Cada petición envía el prompt, la foto del cliente y
las imágenes de las prendas, pide la imagen en la misma proporción de la foto y usa `store=False` (Google no guarda
la conversación). Las imágenes generadas llevan la marca de agua invisible SynthID.

**Cambiar de proveedor** (OpenAI, Meta, etc.) sin tocar el resto del backend:

1. Crear `adapter/<proveedor>_generator.py` con una clase que implemente `ImageGenerator` (`port/image_generator.py`):
   recibe un `GenerationRequest` (prompt, foto, prendas en orden) y devuelve un `GeneratedImage`. Los fallos se
   lanzan como `GenerationFailedError` con un mensaje seguro en español y `retryable=True/False`.
2. Registrarlo en `_build_generator` de `container.py` y agregar el nombre en `generator_provider` de `config.py`.
3. Agregar las variables que necesite al `.env`.

Los prompts, la cola, el tiempo máximo y los reintentos son comunes a todos los proveedores.

## Seguridad

- Token de sesión aleatorio, expiración por inactividad y por vida máxima, cupo máximo de sesiones.
- Foto: formato real, límites de bytes y píxeles antes de decodificar, sin EXIF, recompresión.
- Cuerpos de petición limitados (por `Content-Length` y contando bytes al vuelo).
- La base de datos se usa solo para lectura; las consultas están parametrizadas (SQLAlchemy), sin SQL armado a mano.
- Cada sesión solo accede a sus propios trabajos de generación.
- Las respuestas con fotos llevan `Cache-Control: no-store`; solo las miniaturas del catálogo permiten caché privada breve.
- Los errores internos no revelan detalles; la clave de la IA y las contraseñas nunca se escriben en logs.
- Los textos de la BD que van al prompt se tratan como datos no confiables (limpieza, recorte y marcado).
- CORS desactivado por defecto; escucha solo en `127.0.0.1`. En producción, usar un proxy inverso (TLS, límites de tasa).
