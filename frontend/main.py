from io import BytesIO
import queue
import threading
import tkinter as tk
import customtkinter as ctk
from tkinter import messagebox, ttk
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen
from PIL import Image, ImageTk

if __package__:
    from .api_client import ApiError, PintappApi
else:
    from api_client import ApiError, PintappApi

try:
    import cv2
    import mediapipe as mp
except ImportError:
    cv2 = None
    mp = None

MODELO_POSE_URL = (
    "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
    "pose_landmarker_full/float16/1/pose_landmarker_full.task"
)
BASE_DIR = Path(__file__).resolve().parent
IMG_DIR = BASE_DIR / "img"


ctk.set_appearance_mode("Light")
ctk.set_default_color_theme("blue")
ventana = tk.Tk()
ventana.title("Pintapp")
ventana.geometry("1200x700")
ventana.config(bg="#eeeeee")

captura_camara = None
detector_pose = None
camara_activa = False
imagen_camara = None
marca_tiempo_camara = 0
temporizador_camara_id = None
temporizador_foto_id = None
contador_foto = None
ultima_foto_rgb = None
foto_subida = False

api = PintappApi()
token_sesion = None
consentimiento_aceptado = False
resultados_api = queue.Queue()
trabajo_generacion_id = None


def ejecutar_api(operacion, al_exito, al_error=None):
    def ejecutar():
        try:
            resultado = operacion()
        except Exception as error:
            resultados_api.put((al_error or mostrar_error_api, error))
        else:
            resultados_api.put((al_exito, resultado))

    threading.Thread(target=ejecutar, daemon=True).start()


def procesar_resultados_api():
    while True:
        try:
            callback, resultado = resultados_api.get_nowait()
        except queue.Empty:
            break
        callback(resultado)
    ventana.after(100, procesar_resultados_api)


def mostrar_error_api(error):
    messagebox.showerror("Error del backend", str(error))


def iniciar_sesion_backend():
    ejecutar_api(api.create_session, recibir_sesion_backend)


def recibir_sesion_backend(respuesta):
    global token_sesion
    token_sesion = respuesta["token"]
    terminos = respuesta["terms"]
    aceptado = messagebox.askyesno(
        "Consentimiento para usar la foto",
        f"{terminos['text']}\n\n¿Aceptas continuar?",
    )
    ejecutar_api(
        lambda: api.answer_consent(token_sesion, aceptado),
        recibir_consentimiento,
    )


def recibir_consentimiento(_respuesta):
    global consentimiento_aceptado, token_sesion
    consentimiento_aceptado = _respuesta is not None
    if not consentimiento_aceptado:
        token_sesion = None
        messagebox.showinfo(
            "Consentimiento requerido",
            "Sin aceptar el aviso no se puede iniciar una sesión de probador.",
        )
        return
    if "texto_camara" in globals():
        texto_camara.config(
            image=logo_camara_tk or "",
            text="Presiona CÁMARA para iniciar\ny tomar tu foto",
        )

carrito = []
panel_carro = None
contenido_carro = None
ancho_carro = 0
posicion_x = 0
animacion_carro_id = None
panel_catalogo_abierto = False
animacion_catalogo_id = None
posicion_catalogo_x = 0
ancho_catalogo = 0
modo_tema = "claro"
variable_modo_tema = tk.StringVar(value=modo_tema)

TEMAS = {
    "claro": {
        "fondo": "#F3F1F7",
        "superficie": "#FFFFFF",
        "texto": "#211D2A",
        "camara": "#E8E5EE",
        "encabezado": "#241B32",
        "columnas": "#E2DEE9",
        "acento": "#6D28D9",
    },
    "oscuro": {
        "fondo": "#15121B",
        "superficie": "#211C2B",
        "texto": "#F5F2FA",
        "camara": "#191521",
        "encabezado": "#100D16",
        "columnas": "#342D40",
        "acento": "#6D28D9",
    },
}


def color_tema(nombre):
    return TEMAS[modo_tema][nombre]


estilo_catalogo = ttk.Style(ventana)
estilo_catalogo.theme_use("clam")


def actualizar_estilo_barra_catalogo(tema):
    estilo_catalogo.configure(
        "Catalogo.Vertical.TScrollbar",
        background=tema["superficie"],
        troughcolor=tema["fondo"],
        bordercolor=tema["superficie"],
        arrowcolor=tema["texto"],
        lightcolor=tema["superficie"],
        darkcolor=tema["superficie"],
        borderwidth=0,
        relief="flat"
    )
    estilo_catalogo.map(
        "Catalogo.Vertical.TScrollbar",
        background=[
            ("active", tema["columnas"]),
            ("!active", tema["superficie"])
        ]
    )


actualizar_estilo_barra_catalogo(TEMAS[modo_tema])


def aplicar_tema(modo):
    global modo_tema
    modo_tema = modo
    variable_modo_tema.set(modo)

    # CustomTkinter conserva sus pares de color y cambia automáticamente
    # entre el primer valor (claro) y el segundo (oscuro).
    ctk.set_appearance_mode("Dark" if modo == "oscuro" else "Light")
    tema = TEMAS[modo]

    fondos = {
        "#eeeeee": tema["fondo"],
        "#202124": tema["fondo"],
        "#f3f1f7": tema["fondo"],
        "#15121b": tema["fondo"],
        "white": tema["superficie"],
        "#ffffff": tema["superficie"],
        "#303134": tema["superficie"],
        "#211c2b": tema["superficie"],
        "#d3d3d3": tema["camara"],
        "#18191a": tema["camara"],
        "#e8e5ee": tema["camara"],
        "#191521": tema["camara"],
        "#333333": tema["encabezado"],
        "#171717": tema["encabezado"],
        "#241b32": tema["encabezado"],
        "#100d16": tema["encabezado"],
        "#cccccc": tema["columnas"],
        "#424448": tema["columnas"],
        "#e2dee9": tema["columnas"],
        "#342d40": tema["columnas"],
    }

    def actualizar_widget(widget):
        # Los controles CTk no deben recibir colores fijos: sus tuplas
        # fg_color/text_color/hover_color ya contienen ambos temas.
        if isinstance(widget, (ctk.CTkFrame, ctk.CTkButton, ctk.CTkLabel)):
            pass
        else:
            try:
                fondo_actual = (
                    str(widget.cget("bg")).lower()
                    if "bg" in widget.keys()
                    else ""
                )
            except (tk.TclError, ValueError):
                fondo_actual = ""

            if isinstance(widget, tk.Frame):
                if not getattr(widget, "_preservar_color_fondo", False):
                    widget.configure(
                        bg=fondos.get(fondo_actual, tema["fondo"])
                    )
            elif isinstance(widget, tk.Label):
                widget.configure(
                    bg=fondos.get(fondo_actual, tema["superficie"]),
                    fg=(
                        "white"
                        if str(widget.cget("fg")).lower() in {"white", "#ffffff"}
                        else tema["texto"]
                    )
                )
            elif isinstance(widget, tk.Button):
                if fondo_actual in {"magenta3", "#c2188b", "#6d28d9", "#a78bfa"}:
                    fondo = tema["acento"]
                elif fondo_actual in {"#333333", "#171717"}:
                    fondo = tema["encabezado"]
                elif fondo_actual in {"#a8dfae", "#efa3a3"}:
                    fondo = fondo_actual
                else:
                    fondo = tema["superficie"]
                widget.configure(
                    bg=fondo,
                    fg=(
                        "white"
                        if str(widget.cget("fg")).lower() in {"white", "#ffffff"}
                        else tema["texto"]
                    )
                )
            elif isinstance(widget, tk.Canvas):
                widget.configure(
                    bg=fondos.get(fondo_actual, tema["superficie"])
                )

        for hijo in widget.winfo_children():
            actualizar_widget(hijo)

    ventana.configure(bg=tema["fondo"])
    actualizar_widget(ventana)

    # Refuerzo de los fondos clásicos que forman la estructura principal.
    for nombre_widget in ("encabezado_principal", "barra_superior", "principal"):
        contenedor = globals().get(nombre_widget)
        if isinstance(contenedor, tk.Frame):
            contenedor.configure(bg=tema["fondo"])

    def aplicar_fondos_estructurales():
        # Consultar el modo vigente en cada ejecución. Así, una tarea
        # diferida nunca repinta el catálogo con el tema anterior.
        if not ventana.winfo_exists():
            return

        tema_actual = TEMAS[modo_tema]
        ventana.configure(bg=tema_actual["fondo"])

        for nombre_widget in (
            "encabezado_principal",
            "barra_superior",
            "principal"
        ):
            contenedor = globals().get(nombre_widget)
            if isinstance(contenedor, tk.Frame):
                contenedor.configure(bg=tema_actual["fondo"])

        logo_actual = globals().get("etiqueta_logo")
        if logo_actual is not None:
            logo_actual.configure(bg=tema_actual["fondo"])

        camara_actual = globals().get("camara")
        if camara_actual is not None:
            camara_actual.configure(bg=tema_actual["camara"])

        texto_actual = globals().get("texto_camara")
        if texto_actual is not None:
            texto_actual.configure(
                bg=tema_actual["camara"],
                fg=tema_actual["texto"]
            )

        # Refrescar todas las capas del catálogo, incluido su contenedor
        # CTk exterior, el área desplazable, el Canvas y su Frame interno.
        catalogo_actual = globals().get("catalogo")
        if catalogo_actual is not None:
            catalogo_actual.configure(
                fg_color=tema_actual["superficie"],
                border_color=tema_actual["columnas"]
            )

        for nombre_widget in (
            "area_catalogo",
            "lienzo_catalogo",
            "contenido_catalogo"
        ):
            superficie = globals().get(nombre_widget)
            if superficie is not None:
                opciones = {
                    "bg": tema_actual["superficie"]
                }
                if isinstance(superficie, tk.Canvas):
                    opciones["highlightbackground"] = tema_actual["superficie"]
                superficie.configure(**opciones)

        actualizar_estilo_barra_catalogo(tema_actual)

        # Mi Selección: fijar los colores del panel y reconstruir sus filas
        # con la paleta vigente. El carrito conserva sus prendas y estados.
        carro_actual = globals().get("panel_carro")
        contenido_actual_carro = globals().get("contenido_carro")
        if carro_actual is not None and carro_actual.winfo_exists():
            carro_actual.configure(
                fg_color=tema_actual["superficie"],
                border_color=tema_actual["columnas"]
            )

            for hijo_panel in carro_actual.winfo_children():
                if hijo_panel == contenido_actual_carro:
                    hijo_panel.configure(bg=tema_actual["superficie"])
                elif isinstance(hijo_panel, tk.Frame):
                    hijo_panel.configure(bg=tema_actual["columnas"])
                    for etiqueta_columna in hijo_panel.winfo_children():
                        if isinstance(etiqueta_columna, tk.Label):
                            etiqueta_columna.configure(
                                bg=tema_actual["columnas"],
                                fg=tema_actual["texto"]
                            )

            # Rehacer las filas evita conservar colores antiguos en controles
            # que ya estaban creados cuando se abrió el desplegable.
            refrescar = globals().get("refrescar_carro")
            if callable(refrescar) and contenido_actual_carro is not None:
                refrescar()

        menu = globals().get("menu_ajustes")
        if menu is not None:
            menu.configure(
                bg=tema_actual["superficie"],
                fg=tema_actual["texto"],
                activebackground=tema_actual["columnas"],
                activeforeground=tema_actual["texto"],
                selectcolor=tema_actual["superficie"]
            )

    aplicar_fondos_estructurales()
    # La segunda pasada vuelve a consultar modo_tema, no una copia antigua.
    ventana.after_idle(aplicar_fondos_estructurales)


# ==========================================
# FUNCIONES DEL CARRO DESPLEGABLE
# ==========================================

def agregar_carro(ropa):
    if not token_sesion:
        messagebox.showerror("Sesión no iniciada", "No hay una sesión activa del backend.")
        return

    ejecutar_api(
        lambda: api.add_to_fitting(token_sesion, ropa["id"]),
        recibir_prenda_agregada,
        lambda error: manejar_error_agregar_prenda(error, ropa),
    )


def manejar_error_agregar_prenda(error, ropa):
    if isinstance(error, ApiError) and error.code == "zone_occupied":
        if messagebox.askyesno(
            "Zona ocupada",
            f"Ya hay una prenda incompatible con «{ropa['name']}».\n"
            "¿Quieres reemplazar la prenda anterior?",
        ):
            ejecutar_api(
                lambda: api.add_to_fitting(
                    token_sesion, ropa["id"], replace=True
                ),
                recibir_prenda_agregada,
            )
        return
    mostrar_error_api(error)


def recibir_prenda_agregada(prenda):
    existente = next(
        (item for item in carrito if item["garment_id"] == prenda["garment_id"]),
        None,
    )
    if existente:
        existente.update(
            nombre=prenda["name"],
            zone=prenda["zone"],
        )
    else:
        carrito.append({
            "garment_id": prenda["garment_id"],
            "nombre": prenda["name"],
            "zone": prenda["zone"],
            "estado": None,
        })

    ejecutar_api(api_action_get_fitting, recibir_fitting)
    if panel_carro is None:
        abrir_carro()


def api_action_get_fitting():
    return api.get_fitting(token_sesion)


def recibir_fitting(respuesta):
    estados = {
        item["garment_id"]: item["estado"] for item in carrito
    }
    carrito.clear()
    carrito.extend(
        {
            "garment_id": item["garment_id"],
            "nombre": item["name"],
            "zone": item["zone"],
            "estado": estados.get(item["garment_id"]),
        }
        for item in respuesta["items"]
    )
    if panel_carro is not None:
        refrescar_carro()


def cambiar_estado(indice, estado):
    carrito[indice]["estado"] = estado
    refrescar_carro()


def eliminar_ropa(indice):
    garment_id = carrito[indice]["garment_id"]
    ejecutar_api(
        lambda: eliminar_prenda_remota(garment_id),
        eliminar_prenda_local,
    )


def eliminar_prenda_remota(garment_id):
    api.remove_from_fitting(token_sesion, garment_id)
    return garment_id


def eliminar_prenda_local(garment_id):
    carrito[:] = [
        item for item in carrito if item["garment_id"] != garment_id
    ]
    if panel_carro is not None:
        refrescar_carro()


def confirmar_seleccion():
    if not token_sesion:
        messagebox.showerror("Sesión no iniciada", "No hay una sesión activa del backend.")
        return
    if not foto_subida:
        messagebox.showwarning(
            "Falta tu foto",
            "Primero inicia la cámara y pulsa «CAPTURAR FOTO».",
        )
        return
    if not carrito:
        messagebox.showwarning(
            "Selección vacía",
            "Agrega al menos una prenda al probador antes de continuar.",
        )
        return
    texto_camara.config(image="", text="Preparando la generación...")
    ejecutar_api(
        lambda: api.finalize_generation(token_sesion),
        iniciar_seguimiento_generacion,
    )


def iniciar_seguimiento_generacion(respuesta):
    global trabajo_generacion_id
    trabajo_generacion_id = respuesta["job_id"]
    texto_camara.config(
        image="",
        text=f"Generación: {respuesta['status']}. Espera un momento...",
    )
    consultar_generacion()


def consultar_generacion():
    if not trabajo_generacion_id or not token_sesion:
        return
    ejecutar_api(
        lambda: api.get_generation(token_sesion, trabajo_generacion_id),
        recibir_estado_generacion,
    )


def recibir_estado_generacion(respuesta):
    estado = respuesta["status"]
    if estado == "completed":
        texto_camara.config(image="", text="Cargando resultado...")
        ejecutar_api(
            lambda: api.get_generation_image(
                token_sesion, respuesta["job_id"]
            ),
            mostrar_resultado_generacion,
        )
    elif estado in ("failed", "timed_out"):
        if respuesta["can_retry"] and messagebox.askyesno(
            "Generación fallida",
            "No se pudo completar la imagen. ¿Quieres reintentar?",
        ):
            ejecutar_api(
                lambda: api.retry_generation(
                    token_sesion, respuesta["job_id"]
                ),
                iniciar_seguimiento_generacion,
            )
        else:
            detalle = respuesta.get("error")
            mensaje = detalle["message"] if detalle else "La generación no se completó."
            messagebox.showerror("Generación fallida", mensaje)
    else:
        texto_camara.config(
            image="",
            text=f"Generación: {estado}. Espera un momento...",
        )
        ventana.after(1500, consultar_generacion)


def mostrar_resultado_generacion(datos):
    global imagen_camara
    imagen = Image.open(BytesIO(datos))
    imagen.thumbnail(
        (max(camara.winfo_width(), 1), max(camara.winfo_height(), 1)),
        Image.Resampling.LANCZOS,
    )
    imagen_camara = ImageTk.PhotoImage(imagen)
    texto_camara.config(image=imagen_camara, text="")


def obtener_modelo_pose():
    ruta_modelo = Path.home() / ".pintapp" / "pose_landmarker_full.task"
    if ruta_modelo.exists():
        return ruta_modelo

    ruta_modelo.parent.mkdir(parents=True, exist_ok=True)
    try:
        with urlopen(MODELO_POSE_URL, timeout=30) as respuesta:
            ruta_modelo.write_bytes(respuesta.read())
    except (OSError, TimeoutError, URLError) as error:
        ruta_modelo.unlink(missing_ok=True)
        raise RuntimeError(
            "No se pudo descargar el modelo de MediaPipe."
        ) from error

    return ruta_modelo


def detectar_camaras():
    """Detectar cámaras que realmente entreguen al menos un fotograma."""
    camaras = []
    # En Windows, probar muchos índices inexistentes puede bloquear la
    # interfaz varios segundos. La cámara principal suele estar en el índice 0.
    for indice in range(5):
        captura = cv2.VideoCapture(indice, cv2.CAP_DSHOW)
        try:
            if captura.isOpened():
                lectura_ok, _fotograma = captura.read()
                if lectura_ok:
                    camaras.append(indice)
        finally:
            captura.release()
    return camaras


def seleccionar_camara(camaras):
    if len(camaras) == 1:
        return camaras[0]

    dialogo = tk.Toplevel(ventana)
    dialogo.title("Seleccionar cámara")
    dialogo.configure(bg=color_tema("fondo"))
    dialogo.resizable(False, False)
    dialogo.transient(ventana)

    seleccion = tk.IntVar(value=camaras[0])
    resultado = [None]

    tk.Label(
        dialogo,
        text="¿Qué cámara quieres usar?",
        bg=color_tema("fondo"),
        fg=color_tema("texto"),
        font=("Arial", 11, "bold")
    ).pack(anchor="w", padx=16, pady=(14, 6))

    for numero, indice in enumerate(camaras, start=1):
        tk.Radiobutton(
            dialogo,
            text=f"Cámara {numero}",
            variable=seleccion,
            value=indice,
            bg=color_tema("fondo"),
            fg=color_tema("texto"),
            selectcolor=color_tema("superficie"),
            activebackground=color_tema("fondo"),
            activeforeground=color_tema("texto")
        ).pack(anchor="w", padx=16)

    botones = tk.Frame(dialogo, bg=color_tema("fondo"))
    botones.pack(fill="x", padx=12, pady=12)

    def confirmar_seleccion():
        resultado[0] = seleccion.get()
        dialogo.destroy()

    tk.Button(
        botones,
        text="Usar cámara",
        command=confirmar_seleccion,
        bg=color_tema("acento"),
        fg="white"
    ).pack(side="right", padx=4)
    tk.Button(
        botones,
        text="Cancelar",
        command=dialogo.destroy,
        bg=color_tema("superficie"),
        fg=color_tema("texto")
    ).pack(side="right", padx=4)

    dialogo.protocol("WM_DELETE_WINDOW", dialogo.destroy)
    dialogo.grab_set()
    dialogo.wait_window()
    return resultado[0]


def iniciar_camara():
    global temporizador_camara_id

    if not token_sesion or not consentimiento_aceptado:
        messagebox.showwarning(
            "Sesión no iniciada",
            "Espera a que el backend confirme el consentimiento antes de tomar la foto.",
        )
        return

    if cv2 is None or mp is None:
        messagebox.showerror(
            "Dependencias faltantes",
            "Instala las dependencias del proyecto con:\n"
            "uv sync"
        )
        return

    texto_camara.config(image="", text="Buscando cámara disponible...")
    ventana.update_idletasks()

    try:
        camaras = detectar_camaras()
    except Exception as error:
        texto_camara.config(
            image=logo_camara_tk or "",
            text="No se pudo comprobar la cámara.\nInténtalo de nuevo."
        )
        messagebox.showerror(
            "Error al buscar la cámara",
            f"No se pudo comprobar el dispositivo.\n\nDetalle: {error}"
        )
        return

    if not camaras:
        texto_camara.config(
            image=logo_camara_tk or "",
            text="No se detectó ninguna cámara disponible."
        )
        messagebox.showerror(
            "Cámara no disponible",
            "No se detectó ninguna cámara que entregue imagen. "
            "Comprueba los permisos de Windows y que otra aplicación "
            "no esté usando la cámara."
        )
        return

    indice_camara = seleccionar_camara(camaras)
    if indice_camara is None:
        return

    boton_camara.configure(text="CANCELAR")
    texto_camara.config(
        image="",
        text="La cámara se activará en 5 segundos.\nPrepárate."
    )
    temporizador_camara_id = ventana.after(
        1000,
        lambda: cuenta_regresiva_camara(indice_camara, 4)
    )


def cuenta_regresiva_camara(indice_camara, segundos):
    global temporizador_camara_id

    temporizador_camara_id = None
    if segundos == 0:
        activar_camara(indice_camara)
        return

    texto_camara.config(
        image="",
        text=f"La cámara se activará en {segundos} segundos.\nPrepárate."
    )
    temporizador_camara_id = ventana.after(
        1000,
        lambda: cuenta_regresiva_camara(indice_camara, segundos - 1)
    )


def activar_camara(indice_camara):
    global captura_camara, detector_pose, camara_activa, marca_tiempo_camara

    texto_camara.config(image="", text="Iniciando cámara...")
    try:
        ruta_modelo = obtener_modelo_pose()
        opciones_pose = mp.tasks.vision.PoseLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(
                model_asset_path=str(ruta_modelo)
            ),
            running_mode=mp.tasks.vision.RunningMode.VIDEO,
            num_poses=1,
            min_pose_detection_confidence=0.5,
            min_pose_presence_confidence=0.5,
            min_tracking_confidence=0.5
        )
        detector_pose = mp.tasks.vision.PoseLandmarker.create_from_options(
            opciones_pose
        )
    except Exception as error:
        try:
            detener_camara()
        except Exception:
            camara_activa = False
            if detector_pose is not None:
                try:
                    detector_pose.close()
                except Exception:
                    pass
                detector_pose = None
        texto_camara.config(
            image=logo_camara_tk or "",
            text="No se pudo iniciar la detección de pose."
        )
        messagebox.showerror(
            "No se pudo iniciar la cámara",
            f"Pintapp encontró un error al preparar la detección.\n\nDetalle: {error}"
        )
        return

    captura = cv2.VideoCapture(indice_camara, cv2.CAP_DSHOW)
    if not captura.isOpened():
        captura.release()
        detener_camara()
        messagebox.showerror(
            "Cámara no disponible",
            "No se pudo abrir la cámara. Verifica que esté conectada y "
            "que ninguna otra aplicación la esté usando."
        )
        return

    captura_camara = captura
    camara_activa = True
    marca_tiempo_camara = 0
    boton_camara.configure(text="CAPTURAR FOTO")
    texto_camara.config(image="", text="")
    actualizar_camara()


def detener_camara():
    global captura_camara, detector_pose, camara_activa, imagen_camara
    global temporizador_camara_id, temporizador_foto_id, contador_foto

    if temporizador_camara_id is not None:
        ventana.after_cancel(temporizador_camara_id)
        temporizador_camara_id = None
    if temporizador_foto_id is not None:
        ventana.after_cancel(temporizador_foto_id)
        temporizador_foto_id = None
    contador_foto = None

    camara_activa = False
    if captura_camara is not None:
        captura_camara.release()
        captura_camara = None
    if detector_pose is not None:
        detector_pose.close()
        detector_pose = None

    imagen_camara = None
    texto_camara.config(
        image=logo_camara_tk or "",
        compound="top",
        text="Presiona CAMARA para iniciar\nla detección de pose"
    )
    boton_camara.configure(text="CAMARA")


def alternar_camara():
    if camara_activa:
        if temporizador_foto_id is not None:
            cancelar_temporizador_foto()
        else:
            iniciar_temporizador_foto()
    elif temporizador_camara_id is not None:
        detener_camara()
    else:
        iniciar_camara()


def iniciar_temporizador_foto():
    global temporizador_foto_id, contador_foto

    if ultima_foto_rgb is None:
        messagebox.showwarning(
            "No hay foto",
            "Espera a que aparezca una imagen de la cámara y vuelve a intentarlo.",
        )
        return

    contador_foto = 5
    boton_camara.configure(text="CANCELAR FOTO")
    temporizador_foto_id = ventana.after(
        1000,
        lambda: cuenta_regresiva_foto(4),
    )


def cuenta_regresiva_foto(segundos):
    global temporizador_foto_id, contador_foto

    temporizador_foto_id = None
    if segundos == 0:
        contador_foto = None
        subir_foto_capturada()
        return

    contador_foto = segundos
    temporizador_foto_id = ventana.after(
        1000,
        lambda: cuenta_regresiva_foto(segundos - 1),
    )


def cancelar_temporizador_foto():
    global temporizador_foto_id, contador_foto

    if temporizador_foto_id is not None:
        ventana.after_cancel(temporizador_foto_id)
        temporizador_foto_id = None
    contador_foto = None
    boton_camara.configure(text="CAPTURAR FOTO")


def subir_foto_capturada():
    global foto_subida

    if ultima_foto_rgb is None:
        detener_camara()
        messagebox.showwarning(
            "No hay foto",
            "Espera a que aparezca una imagen de la cámara y vuelve a intentarlo.",
        )
        return

    detener_camara()
    buffer_foto = BytesIO()
    Image.fromarray(ultima_foto_rgb).save(
        buffer_foto, format="JPEG", quality=90
    )
    foto = buffer_foto.getvalue()
    texto_camara.config(image="", text="Subiendo tu foto al probador...")
    boton_camara.configure(state="disabled")
    ejecutar_api(
        lambda: api.upload_photo(token_sesion, foto),
        recibir_foto_subida,
        recibir_error_foto,
    )


def recibir_error_foto(error):
    boton_camara.configure(state="normal", text="CÁMARA")
    texto_camara.config(
        image=logo_camara_tk or "",
        text="No se pudo subir la foto. Puedes volver a intentarlo.",
    )
    mostrar_error_api(error)


def recibir_foto_subida(respuesta):
    global foto_subida
    foto_subida = respuesta["size_bytes"] > 0
    boton_camara.configure(state="normal", text="CÁMARA")
    texto_camara.config(
        image=logo_camara_tk or "",
        text="Foto lista. Elige prendas y confirma la selección.",
    )
    messagebox.showinfo("Foto lista", "Tu foto quedó cargada en la sesión.")


def actualizar_camara():
    global imagen_camara, marca_tiempo_camara, ultima_foto_rgb, contador_foto

    if not camara_activa or captura_camara is None:
        return

    lectura_exitosa, frame = captura_camara.read()
    if not lectura_exitosa:
        detener_camara()
        messagebox.showerror(
            "Error de cámara",
            "La cámara dejó de entregar imágenes."
        )
        return

    frame = cv2.flip(frame, 1)
    frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    ultima_foto_rgb = frame_rgb.copy()
    imagen_mp = mp.Image(
        image_format=mp.ImageFormat.SRGB,
        data=frame_rgb
    )
    marca_tiempo_camara += 33
    timestamp = marca_tiempo_camara
    resultado = detector_pose.detect_for_video(imagen_mp, timestamp)

    if resultado.pose_landmarks:
        alto_frame, ancho_frame = frame_rgb.shape[:2]
        for landmarks in resultado.pose_landmarks:
            for conexion in mp.tasks.vision.PoseLandmarksConnections.POSE_LANDMARKS:
                inicio = landmarks[conexion.start]
                fin = landmarks[conexion.end]
                punto_inicio = (
                    int(inicio.x * ancho_frame),
                    int(inicio.y * alto_frame)
                )
                punto_fin = (
                    int(fin.x * ancho_frame),
                    int(fin.y * alto_frame)
                )
                cv2.line(
                    frame_rgb,
                    punto_inicio,
                    punto_fin,
                    (0, 255, 0),
                    2
                )
            for landmark in landmarks:
                punto = (
                    int(landmark.x * ancho_frame),
                    int(landmark.y * alto_frame)
                )
                cv2.circle(frame_rgb, punto, 4, (255, 0, 0), -1)

    ancho = max(camara.winfo_width(), 1)
    alto = max(camara.winfo_height(), 1)

    if contador_foto is not None:
        alto_frame, ancho_frame = frame_rgb.shape[:2]
        texto = str(contador_foto)
        escala = max(2.0, min(ancho_frame / 180.0, alto_frame / 100.0))
        grosor = max(4, int(escala * 2))
        tipo_letra = cv2.FONT_HERSHEY_SIMPLEX
        (ancho_texto, alto_texto), _ = cv2.getTextSize(
            texto,
            tipo_letra,
            escala,
            grosor,
        )
        x = (ancho_frame - ancho_texto) // 2
        y = (alto_frame + alto_texto) // 2
        cv2.putText(
            frame_rgb,
            texto,
            (x, y),
            tipo_letra,
            escala,
            (0, 0, 0),
            grosor + 6,
            cv2.LINE_AA,
        )
        cv2.putText(
            frame_rgb,
            texto,
            (x, y),
            tipo_letra,
            escala,
            (255, 255, 255),
            grosor,
            cv2.LINE_AA,
        )

    imagen = Image.fromarray(frame_rgb)
    imagen.thumbnail((ancho, alto), Image.Resampling.LANCZOS)
    imagen_camara = ImageTk.PhotoImage(imagen)
    texto_camara.config(image=imagen_camara, text="")
    ventana.after(15, actualizar_camara)


def refrescar_carro():

    for elemento in contenido_carro.winfo_children():
        elemento.destroy()

    for indice, ropa in enumerate(carrito):

        fila = tk.Frame(
            contenido_carro,
            bg=color_tema("fondo"),
            pady=8
        )

        fila.pack(fill="x", padx=10, pady=4)

        fila.grid_columnconfigure(0, weight=1)
        fila.grid_columnconfigure(1, minsize=78)
        fila.grid_columnconfigure(2, minsize=86)
        fila.grid_columnconfigure(3, minsize=76)

        nombre = tk.Label(
            fila,
            text=ropa["nombre"],
            bg=color_tema("fondo"),
            fg=color_tema("texto"),
            anchor="w",
            width=22,
            font=("Arial", 10)
        )

        nombre.grid(row=0, column=0, sticky="ew", padx=5)

        # Accion de compra: sustituye el indicador tecnico por una palabra clara.
        ctk.CTkButton(
            fila,
            text="Comprar",
            width=72,
            height=30,
            corner_radius=9,
            font=("Arial", 9, "bold"),
            fg_color=(
                ("#A8DDB0", "#28633A")
                if ropa["estado"] == "aprobado"
                else (TEMAS["claro"]["superficie"], TEMAS["oscuro"]["superficie"])
            ),
            hover_color=("#BFE8C5", "#347B49"),
            text_color=(TEMAS["claro"]["texto"], TEMAS["oscuro"]["texto"]),
            command=lambda i=indice: cambiar_estado(i, "aprobado")
        ).grid(row=0, column=1, padx=2)

        # Accion para descartar la prenda de la compra.
        ctk.CTkButton(
            fila,
            text="Descartar",
            width=80,
            height=30,
            corner_radius=9,
            font=("Arial", 9, "bold"),
            fg_color=(
                ("#EFA3A3", "#823B45")
                if ropa["estado"] == "rechazado"
                else (TEMAS["claro"]["superficie"], TEMAS["oscuro"]["superficie"])
            ),
            hover_color=("#F5BABA", "#984A55"),
            text_color=(TEMAS["claro"]["texto"], TEMAS["oscuro"]["texto"]),
            command=lambda i=indice: cambiar_estado(i, "rechazado")
        ).grid(row=0, column=2, padx=2)

        # Eliminar la prenda de la selección.
        ctk.CTkButton(
            fila,
            text="Eliminar",
            width=70,
            height=30,
            corner_radius=9,
            font=("Arial", 9, "bold"),
            fg_color=(TEMAS["claro"]["superficie"], TEMAS["oscuro"]["superficie"]),
            hover_color=("#F5BABA", "#823B45"),
            text_color=(TEMAS["claro"]["texto"], TEMAS["oscuro"]["texto"]),
            command=lambda i=indice: eliminar_ropa(i)
        ).grid(row=0, column=3, padx=2)


def cerrar_carro():
    global animacion_carro_id

    if panel_carro is None:
        return

    if animacion_carro_id is not None:
        ventana.after_cancel(animacion_carro_id)
        animacion_carro_id = None
    deslizar_cerrar()


def deslizar_abrir(x):

    global posicion_x, animacion_carro_id

    if panel_carro is None:
        return

    animacion_carro_id = None
    posicion_x = min(x + 30, 0)
    panel_carro.place_configure(
        x=posicion_x,
        y=0,
        relheight=1
    )

    if posicion_x < 0:
        animacion_carro_id = ventana.after(
            10,
            lambda: deslizar_abrir(posicion_x)
        )


def deslizar_cerrar():

    global posicion_x, animacion_carro_id

    if panel_carro is None:
        return

    animacion_carro_id = None
    posicion_x = max(posicion_x - 30, -ancho_carro)
    panel_carro.place_configure(
        x=posicion_x,
        y=0,
        relheight=1
    )

    if posicion_x > -ancho_carro:
        animacion_carro_id = ventana.after(10, deslizar_cerrar)
    else:
        finalizar_cierre()


def finalizar_cierre():

    global panel_carro, contenido_carro, animacion_carro_id

    if panel_carro is not None:
        panel_carro.destroy()

    panel_carro = None
    contenido_carro = None
    animacion_carro_id = None


def cerrar_carro_si_hace_clic_fuera(evento):
    if panel_carro is None:
        return

    widget = evento.widget
    while widget is not None:
        if widget == panel_carro:
            return
        widget = getattr(widget, "master", None)

    cerrar_carro()


def abrir_carro():

    global panel_carro
    global contenido_carro
    global ancho_carro
    global posicion_x

    if panel_carro is not None:
        return
    if panel_catalogo_abierto:
        cerrar_catalogo()

    ventana.update_idletasks()

    ancho_carro = int(ventana.winfo_width() * 0.40)
    posicion_x = -ancho_carro

    # Panel integrado en la ventana principal, sin transparencia global.
    panel_carro = ctk.CTkFrame(
        ventana,
        width=ancho_carro,
        height=ventana.winfo_height(),
        fg_color=(TEMAS["claro"]["superficie"], TEMAS["oscuro"]["superficie"]),
        corner_radius=18,
        border_width=1,
        border_color=(TEMAS["claro"]["columnas"], TEMAS["oscuro"]["columnas"])
    )
    panel_carro.place(
        x=posicion_x,
        y=0,
        relheight=1
    )
    panel_carro.lift()

    # Encabezado visual integrado con la identidad de Pintapp.
    encabezado_carro = ctk.CTkFrame(
        panel_carro,
        fg_color=(TEMAS["claro"]["encabezado"], TEMAS["oscuro"]["encabezado"]),
        corner_radius=14
    )
    encabezado_carro.pack(fill="x", padx=10, pady=10)

    bloque_titulo = ctk.CTkFrame(encabezado_carro, fg_color="transparent")
    bloque_titulo.pack(side="left", padx=15, pady=10)

    ctk.CTkLabel(
        bloque_titulo,
        text="MI SELECCIÓN",
        text_color="#FFFFFF",
        font=("Arial", 16, "bold")
    ).pack(anchor="w")

    ctk.CTkLabel(
        bloque_titulo,
        text="Prendas que estás preparando",
        text_color="#DED5EA",
        font=("Arial", 10)
    ).pack(anchor="w", pady=(2, 0))

    ctk.CTkButton(
        encabezado_carro,
        text="×",
        width=34,
        height=32,
        corner_radius=10,
        fg_color="#3B2B50",
        hover_color="#5520B5",
        text_color="#FFFFFF",
        font=("Arial", 18, "bold"),
        command=cerrar_carro
    ).pack(side="right", padx=10, pady=10)

    # Columnas de aprobacion
    columnas = tk.Frame(panel_carro, bg=color_tema("columnas"))
    columnas.pack(fill="x", padx=10, pady=5)

    columnas.grid_columnconfigure(0, weight=1)
    columnas.grid_columnconfigure(1, minsize=78)
    columnas.grid_columnconfigure(2, minsize=86)
    columnas.grid_columnconfigure(3, minsize=76)

    tk.Label(
        columnas,
        text="PRENDA",
        bg=color_tema("columnas"),
        fg=color_tema("texto"),
        font=("Arial", 9, "bold"),
        anchor="w"
    ).grid(row=0, column=0, sticky="ew", padx=5)

    tk.Label(
        columnas,
        text="COMPRAR",
        bg=color_tema("columnas"),
        fg=color_tema("texto"),
        font=("Arial", 8, "bold")
    ).grid(row=0, column=1)

    tk.Label(
        columnas,
        text="DESCARTAR",
        bg=color_tema("columnas"),
        fg=color_tema("texto"),
        font=("Arial", 8, "bold")
    ).grid(row=0, column=2)

    tk.Label(
        columnas,
        text="ELIMINAR",
        bg=color_tema("columnas"),
        fg=color_tema("texto"),
        font=("Arial", 8, "bold")
    ).grid(row=0, column=3)

    # Contenido de la lista
    contenido_carro = tk.Frame(
        panel_carro,
        bg=color_tema("superficie")
    )
    contenido_carro.pack(fill="both", expand=True)

    refrescar_carro()
    if token_sesion:
        ejecutar_api(api_action_get_fitting, recibir_fitting)

    ctk.CTkButton(
        panel_carro,
        text="CONFIRMAR SELECCIÓN",
        height=44,
        corner_radius=13,
        fg_color=(TEMAS["claro"]["acento"], TEMAS["oscuro"]["acento"]),
        hover_color=("#5520B5", "#5520B5"),
        text_color="#FFFFFF",
        font=("Arial", 11, "bold"),
        command=confirmar_seleccion
    ).pack(fill="x", padx=10, pady=15)

    # Animacion horizontal dentro de la aplicacion
    deslizar_abrir(posicion_x)


ventana.bind("<Button-1>", cerrar_carro_si_hace_clic_fuera, add="+")


# ==========================================
# ENCABEZADO PRINCIPAL
# ==========================================

encabezado_principal = tk.Frame(ventana, bg="#eeeeee")
encabezado_principal.pack(fill="x", padx=15, pady=10)

barra_superior = tk.Frame(encabezado_principal, bg="#eeeeee")
barra_superior.pack(fill="x")

ctk.CTkButton(
    barra_superior,
    text="▣ MI SELECCIÓN",
    font=("Arial", 11, "bold"),
    command=abrir_carro,
    height=38,
    corner_radius=12,
    fg_color=(TEMAS["claro"]["acento"], TEMAS["oscuro"]["acento"]),
    hover_color=("#5520B5", "#5520B5"),
    text_color="#FFFFFF"
).pack(side="left", padx=(0, 8))

ctk.CTkButton(
    barra_superior,
    text="▦ CATÁLOGO",
    font=("Arial", 11, "bold"),
    command=lambda: abrir_catalogo(),
    height=38,
    corner_radius=12,
    fg_color=(TEMAS["claro"]["superficie"], TEMAS["oscuro"]["superficie"]),
    hover_color=(TEMAS["claro"]["columnas"], TEMAS["oscuro"]["columnas"]),
    text_color=(TEMAS["claro"]["texto"], TEMAS["oscuro"]["texto"]),
    border_width=1,
    border_color=(TEMAS["claro"]["columnas"], TEMAS["oscuro"]["columnas"])
).pack(side="left")

menu_ajustes = tk.Menu(
    ventana,
    tearoff=False,
    bg=color_tema("superficie"),
    fg=color_tema("texto"),
    selectcolor=color_tema("superficie")
)
menu_ajustes.add_radiobutton(
    label="Modo claro",
    variable=variable_modo_tema,
    value="claro",
    command=lambda: aplicar_tema("claro")
)
menu_ajustes.add_radiobutton(
    label="Modo oscuro",
    variable=variable_modo_tema,
    value="oscuro",
    command=lambda: aplicar_tema("oscuro")
)


def abrir_ajustes():
    try:
        menu_ajustes.tk_popup(
            boton_ajustes.winfo_rootx(),
            boton_ajustes.winfo_rooty() + boton_ajustes.winfo_height()
        )
    finally:
        menu_ajustes.grab_release()


boton_ajustes = ctk.CTkButton(
    barra_superior,
    text="⚙ Ajustes",
    command=abrir_ajustes,
    height=38,
    corner_radius=12,
    fg_color=(TEMAS["claro"]["superficie"], TEMAS["oscuro"]["superficie"]),
    hover_color=(TEMAS["claro"]["columnas"], TEMAS["oscuro"]["columnas"]),
    text_color=(TEMAS["claro"]["texto"], TEMAS["oscuro"]["texto"]),
    border_width=1,
    border_color=(TEMAS["claro"]["columnas"], TEMAS["oscuro"]["columnas"])
)
boton_ajustes.pack(side="right")

try:
    logo = Image.open(IMG_DIR / "Pintapp_TXT.png")
    logo.thumbnail((360, 100), Image.Resampling.LANCZOS)
    logo_tk = ImageTk.PhotoImage(logo)
    etiqueta_logo = tk.Label(
        encabezado_principal,
        image=logo_tk,
        bg="#eeeeee"
    )
    etiqueta_logo.image = logo_tk
    etiqueta_logo.pack(side="top")
except (FileNotFoundError, OSError) as error:
    print(f"No se pudo cargar el logo de Pintapp: {error}")
    tk.Label(
        encabezado_principal,
        text="Pintapp",
        bg="#eeeeee",
        font=("Arial", 24, "bold")
    ).pack(side="top")


# ==========================================
# CONTENEDOR PRINCIPAL
# ==========================================

principal = tk.Frame(ventana, bg="#eeeeee")
principal.pack(fill="both", expand=True, padx=10, pady=10)


# ==========================================
# CAMARA / CENTRO
# ==========================================

centro = ctk.CTkFrame(
    principal,
    fg_color=(TEMAS["claro"]["superficie"], TEMAS["oscuro"]["superficie"]),
    corner_radius=20,
    border_width=1,
    border_color=(TEMAS["claro"]["columnas"], TEMAS["oscuro"]["columnas"])
)

centro.pack(side="left", fill="both", expand=True, padx=5)

boton_camara = ctk.CTkButton(
    centro,
    text="CÁMARA",
    height=46,
    width=190,
    corner_radius=14,
    fg_color=(TEMAS["claro"]["acento"], TEMAS["oscuro"]["acento"]),
    hover_color=("#5520B5", "#5520B5"),
    text_color="#FFFFFF",
    font=("Arial", 14, "bold"),
    command=alternar_camara
)
boton_camara.pack(side="bottom", pady=12)

camara = tk.Frame(
    centro,
    bg="#d3d3d3",
    bd=2,
    relief="sunken"
)

camara.pack(fill="both", expand=True, padx=15, pady=10)

try:
    logo_camara = Image.open(IMG_DIR / "pintapp_oficial.png")
    logo_camara.thumbnail((160, 160), Image.Resampling.LANCZOS)
    logo_camara_tk = ImageTk.PhotoImage(logo_camara)
except (FileNotFoundError, OSError) as error:
    print(f"No se pudo cargar el logo de la cámara: {error}")
    logo_camara_tk = None

texto_camara = tk.Label(
    camara,
    text="Presiona CAMARA para iniciar\nla detección de pose",
    bg="#d3d3d3",
    image=logo_camara_tk or "",
    compound="top",
    font=("Arial", 14)
)
texto_camara.image = logo_camara_tk
texto_camara.pack(expand=True)

def cerrar_aplicacion():
    """Cerrar Pintapp liberando recursos y cancelando tareas pendientes."""
    global captura_camara, detector_pose, camara_activa, imagen_camara
    global temporizador_camara_id, temporizador_foto_id, contador_foto
    global animacion_carro_id, animacion_catalogo_id

    # Evitar que las animaciones o la cuenta regresiva sigan ejecutándose
    # mientras se destruye la ventana.
    for tarea_id in (
        temporizador_camara_id,
        temporizador_foto_id,
        animacion_carro_id,
        animacion_catalogo_id
    ):
        if tarea_id is not None:
            try:
                ventana.after_cancel(tarea_id)
            except (tk.TclError, ValueError):
                pass

    temporizador_camara_id = None
    temporizador_foto_id = None
    contador_foto = None
    animacion_carro_id = None
    animacion_catalogo_id = None
    camara_activa = False

    # Liberar primero la cámara y después el detector, sin impedir el cierre
    # si alguno de los recursos ya se había cerrado o produce una excepción.
    if captura_camara is not None:
        try:
            captura_camara.release()
        except Exception as error:
            print(f"Advertencia al liberar la cámara: {error}")
        finally:
            captura_camara = None

    if detector_pose is not None:
        try:
            detector_pose.close()
        except Exception as error:
            print(f"Advertencia al cerrar MediaPipe: {error}")
        finally:
            detector_pose = None

    if token_sesion:
        try:
            PintappApi(timeout=2).end_session(token_sesion)
        except ApiError as error:
            messagebox.showwarning(
                "No se pudo cerrar la sesión",
                f"La aplicación se cerrará, pero el backend no confirmó el cierre:\n{error}",
            )

    imagen_camara = None

    try:
        ventana.quit()
    finally:
        try:
            ventana.destroy()
        except tk.TclError:
            pass


ventana.protocol("WM_DELETE_WINDOW", cerrar_aplicacion)


# ==========================================
# CATALOGO DE ROPA
# ==========================================

catalogo = ctk.CTkFrame(
    ventana,
    fg_color=(TEMAS["claro"]["superficie"], TEMAS["oscuro"]["superficie"]),
    corner_radius=20,
    border_width=1,
    border_color=(TEMAS["claro"]["columnas"], TEMAS["oscuro"]["columnas"]),
    width=312,
    height=ventana.winfo_height()
)
catalogo.pack_propagate(False)

encabezado_catalogo = ctk.CTkFrame(
    catalogo,
    fg_color=(TEMAS["claro"]["encabezado"], TEMAS["oscuro"]["encabezado"]),
    corner_radius=14
)
encabezado_catalogo.pack(fill="x", padx=10, pady=10)

ctk.CTkLabel(
    encabezado_catalogo,
    text="TU CATÁLOGO",
    text_color="#FFFFFF",
    font=("Arial", 16, "bold")
).pack(side="left", padx=16, pady=(12, 2))

ctk.CTkButton(
    encabezado_catalogo,
    text="×",
    width=34,
    height=32,
    corner_radius=10,
    fg_color="#3B2B50",
    hover_color="#5520B5",
    text_color="#FFFFFF",
    font=("Arial", 18, "bold"),
    command=lambda: cerrar_catalogo()
).pack(side="right", padx=8, pady=8)


def abrir_catalogo():
    global panel_catalogo_abierto, animacion_catalogo_id
    global posicion_catalogo_x, ancho_catalogo

    if panel_catalogo_abierto:
        return
    if panel_carro is not None:
        cerrar_carro()

    ventana.update_idletasks()
    ancho_catalogo = min(312, int(ventana.winfo_width() * 0.42))
    posicion_catalogo_x = ventana.winfo_width()
    panel_catalogo_abierto = True
    catalogo.configure(width=ancho_catalogo, height=ventana.winfo_height())
    catalogo.place(
        x=posicion_catalogo_x,
        y=0,
        relheight=1
    )
    catalogo.lift()
    cargar_catalogo()
    deslizar_catalogo_abrir()


def deslizar_catalogo_abrir():
    global posicion_catalogo_x, animacion_catalogo_id
    destino = ventana.winfo_width() - ancho_catalogo - 8
    posicion_catalogo_x = max(destino, posicion_catalogo_x - 30)
    catalogo.place_configure(x=posicion_catalogo_x, y=0, relheight=1)
    if posicion_catalogo_x > destino:
        animacion_catalogo_id = ventana.after(10, deslizar_catalogo_abrir)
    else:
        animacion_catalogo_id = None


def cerrar_catalogo():
    global panel_catalogo_abierto, animacion_catalogo_id
    if not panel_catalogo_abierto:
        return
    if animacion_catalogo_id is not None:
        ventana.after_cancel(animacion_catalogo_id)
        animacion_catalogo_id = None
    deslizar_catalogo_cerrar()


def deslizar_catalogo_cerrar():
    global posicion_catalogo_x, animacion_catalogo_id, panel_catalogo_abierto
    posicion_catalogo_x = min(ventana.winfo_width(), posicion_catalogo_x + 30)
    catalogo.place_configure(x=posicion_catalogo_x, y=0, relheight=1)
    if posicion_catalogo_x < ventana.winfo_width():
        animacion_catalogo_id = ventana.after(10, deslizar_catalogo_cerrar)
    else:
        catalogo.place_forget()
        panel_catalogo_abierto = False
        animacion_catalogo_id = None


def cerrar_catalogo_si_hace_clic_fuera(evento):
    if not panel_catalogo_abierto:
        return
    widget = evento.widget
    while widget is not None:
        if widget == catalogo:
            return
        widget = getattr(widget, "master", None)
    cerrar_catalogo()


ventana.bind("<Button-1>", cerrar_catalogo_si_hace_clic_fuera, add="+")

area_catalogo = tk.Frame(catalogo, bg="white")
area_catalogo.pack(fill="both", expand=True, padx=5, pady=(0, 5))
area_catalogo.grid_rowconfigure(0, weight=1)
area_catalogo.grid_columnconfigure(0, weight=1)

lienzo_catalogo = tk.Canvas(
    area_catalogo,
    bg="white",
    highlightthickness=0
)
lienzo_catalogo.grid(row=0, column=0, sticky="nsew")

barra_catalogo = ttk.Scrollbar(
    area_catalogo,
    orient="vertical",
    command=lienzo_catalogo.yview,
    style="Catalogo.Vertical.TScrollbar"
)
lienzo_catalogo.configure(yscrollcommand=barra_catalogo.set)

contenido_catalogo = tk.Frame(lienzo_catalogo, bg="white")
ventana_catalogo = lienzo_catalogo.create_window(
    (0, 0),
    window=contenido_catalogo,
    anchor="nw"
)


def actualizar_region_catalogo(_evento=None):
    lienzo_catalogo.configure(
        scrollregion=lienzo_catalogo.bbox("all")
    )
    if contenido_catalogo.winfo_reqheight() > lienzo_catalogo.winfo_height():
        area_catalogo.grid_columnconfigure(1, minsize=barra_catalogo.winfo_reqwidth())
        barra_catalogo.grid(row=0, column=1, sticky="ns")
    else:
        barra_catalogo.grid_remove()
        area_catalogo.grid_columnconfigure(1, minsize=0)


def ajustar_ancho_catalogo(evento):
    lienzo_catalogo.itemconfigure(ventana_catalogo, width=evento.width)
    actualizar_region_catalogo()


def desplazar_catalogo(evento):
    widget = ventana.winfo_containing(evento.x_root, evento.y_root)
    while widget is not None:
        if widget == catalogo:
            lienzo_catalogo.yview_scroll(
                -int(evento.delta / 120),
                "units"
            )
            return "break"
        widget = widget.master


contenido_catalogo.bind("<Configure>", actualizar_region_catalogo)
lienzo_catalogo.bind("<Configure>", ajustar_ancho_catalogo)
ventana.bind_all("<MouseWheel>", desplazar_catalogo, add="+")


catalogo_photo_refs = []
catalogo_categorias = []
catalogo_prendas = []
catalogo_imagenes = {}
catalogo_total = 0
catalogo_offset = 0
catalogo_cargando = False
catalogo_siguiente_boton = None


def cargar_catalogo(offset=0):
    global catalogo_cargando, catalogo_siguiente_boton

    if not token_sesion:
        messagebox.showwarning(
            "Sesión no iniciada",
            "No se puede cargar el catálogo hasta conectarse al backend.",
        )
        return
    if catalogo_cargando:
        return
    catalogo_cargando = True

    if offset == 0:
        catalogo_siguiente_boton = None
        for elemento in contenido_catalogo.winfo_children():
            elemento.destroy()
        ctk.CTkLabel(
            contenido_catalogo,
            text="Cargando catálogo...",
            text_color=(TEMAS["claro"]["texto"], TEMAS["oscuro"]["texto"]),
        ).pack(padx=10, pady=20)
    elif catalogo_siguiente_boton is not None:
        catalogo_siguiente_boton.configure(
            state="disabled", text="Cargando..."
        )

    token = token_sesion

    def obtener_datos():
        categorias = api.get_categories(token)
        pagina = api.get_garments(token, limit=20, offset=offset)
        imagenes = {}
        for prenda in pagina["items"]:
            try:
                imagenes[prenda["id"]] = api.get_garment_image(token, prenda["id"])
            except ApiError as error:
                if error.status_code != 404:
                    raise
        return categorias, pagina, imagenes

    ejecutar_api(obtener_datos, mostrar_catalogo, mostrar_error_catalogo)


def mostrar_error_catalogo(error):
    global catalogo_cargando
    catalogo_cargando = False
    if catalogo_siguiente_boton is not None:
        catalogo_siguiente_boton.configure(
            state="normal",
            text=f"Cargar más ({catalogo_offset}/{catalogo_total})",
        )
    if not catalogo_prendas:
        for elemento in contenido_catalogo.winfo_children():
            elemento.destroy()
    ctk.CTkLabel(
        contenido_catalogo,
        text=f"No se pudo cargar el catálogo:\n{error}",
        text_color=("#9B1C1C", "#FCA5A5"),
        wraplength=250,
    ).pack(padx=10, pady=15)
    ctk.CTkButton(
        contenido_catalogo,
        text="Reintentar",
        command=cargar_catalogo,
    ).pack(padx=10, pady=5)


def mostrar_catalogo(datos):
    global catalogo_categorias, catalogo_prendas, catalogo_imagenes
    global catalogo_total, catalogo_offset, catalogo_cargando
    global catalogo_siguiente_boton

    categorias, pagina, imagenes = datos
    catalogo_cargando = False
    if pagina["offset"] == 0:
        catalogo_categorias = categorias
        catalogo_prendas = []
        catalogo_imagenes = {}
    catalogo_categorias = categorias
    catalogo_prendas.extend(pagina["items"])
    catalogo_imagenes.update(imagenes)
    catalogo_offset = pagina["offset"] + len(pagina["items"])
    catalogo_total = pagina["total"]
    catalogo_photo_refs.clear()
    for elemento in contenido_catalogo.winfo_children():
        elemento.destroy()

    prendas_por_categoria = {
        categoria["name"]: [] for categoria in catalogo_categorias
    }
    for prenda in catalogo_prendas:
        for categoria in prenda["categories"]:
            if categoria in prendas_por_categoria:
                prendas_por_categoria[categoria].append(prenda)

    if not catalogo_categorias:
        ctk.CTkLabel(
            contenido_catalogo,
            text="No hay prendas disponibles en el catálogo.",
            text_color=(TEMAS["claro"]["texto"], TEMAS["oscuro"]["texto"]),
            wraplength=250,
        ).pack(padx=10, pady=20)
        return

    if not catalogo_prendas:
        ctk.CTkLabel(
            contenido_catalogo,
            text="No hay prendas disponibles en el catálogo.",
            text_color=(TEMAS["claro"]["texto"], TEMAS["oscuro"]["texto"]),
            wraplength=250,
        ).pack(padx=10, pady=20)

    for categoria in catalogo_categorias:
        prendas = prendas_por_categoria[categoria["name"]]
        if not prendas:
            continue

        bloque = ctk.CTkFrame(contenido_catalogo, fg_color="transparent")
        bloque.pack(fill="x", padx=8, pady=5)
        fila = ctk.CTkFrame(
            bloque,
            fg_color=(TEMAS["claro"]["columnas"], TEMAS["oscuro"]["columnas"]),
            corner_radius=12,
        )
        fila.pack(fill="x")
        panel = ctk.CTkFrame(bloque, fg_color="transparent")

        ctk.CTkLabel(
            fila,
            text=f"{categoria['name']} ({categoria['garment_count']})",
            text_color=(TEMAS["claro"]["texto"], TEMAS["oscuro"]["texto"]),
            font=("Arial", 12, "bold"),
            anchor="w",
        ).pack(side="left", padx=12, pady=9, fill="x", expand=True)
        boton = ctk.CTkButton(
            fila,
            text="⌄",
            width=34,
            height=30,
        )
        boton.pack(side="right", padx=7, pady=5)
        boton.configure(
            command=lambda b=boton, p=panel: desplegar_categoria(b, p)
        )

        panel.grid_columnconfigure(0, weight=1, uniform="catalogo_tarjetas")
        panel.grid_columnconfigure(1, weight=1, uniform="catalogo_tarjetas")
        for indice, prenda in enumerate(prendas):
            tarjeta = ctk.CTkFrame(
                panel,
                fg_color=(TEMAS["claro"]["superficie"], TEMAS["oscuro"]["superficie"]),
                corner_radius=14,
                border_width=1,
                border_color=(TEMAS["claro"]["columnas"], TEMAS["oscuro"]["columnas"]),
            )
            tarjeta.grid(
                row=indice // 2,
                column=indice % 2,
                sticky="nsew",
                padx=4,
                pady=5,
            )

            datos_imagen = catalogo_imagenes.get(prenda["id"])
            if datos_imagen:
                miniatura = Image.open(BytesIO(datos_imagen))
                miniatura.thumbnail((90, 72), Image.Resampling.LANCZOS)
                referencia = ImageTk.PhotoImage(miniatura)
                catalogo_photo_refs.append(referencia)
                ctk.CTkLabel(tarjeta, text="", image=referencia).pack(
                    padx=5, pady=(7, 3)
                )
            else:
                ctk.CTkLabel(
                    tarjeta,
                    text="Sin imagen",
                    height=72,
                    text_color=(TEMAS["claro"]["texto"], TEMAS["oscuro"]["texto"]),
                ).pack(padx=5, pady=(7, 3))

            ctk.CTkLabel(
                tarjeta,
                text=prenda["name"],
                text_color=(TEMAS["claro"]["texto"], TEMAS["oscuro"]["texto"]),
                font=("Arial", 9, "bold"),
                wraplength=125,
            ).pack(fill="x", padx=5, pady=(2, 1))
            ctk.CTkLabel(
                tarjeta,
                text=f"{prenda['size']} · {prenda['color']} · ${prenda['price']}",
                text_color=(TEMAS["claro"]["texto"], TEMAS["oscuro"]["texto"]),
                font=("Arial", 8),
                wraplength=125,
            ).pack(fill="x", padx=5, pady=(0, 4))
            ctk.CTkButton(
                tarjeta,
                text="Agregar al probador" if prenda["tryable"] else "No disponible",
                height=30,
                corner_radius=11,
                fg_color="#6D28D9",
                hover_color="#5520B5",
                text_color="#FFFFFF",
                font=("Arial", 9, "bold"),
                state="normal" if prenda["tryable"] else "disabled",
                command=lambda item=prenda: agregar_carro(item),
            ).pack(fill="x", padx=7, pady=(0, 7))

    if catalogo_offset < catalogo_total:
        catalogo_siguiente_boton = ctk.CTkButton(
            contenido_catalogo,
            text=f"Cargar más ({catalogo_offset}/{catalogo_total})",
            command=lambda: cargar_catalogo(catalogo_offset),
        )
        catalogo_siguiente_boton.pack(fill="x", padx=10, pady=10)


def desplegar_categoria(boton, panel):

    if panel.winfo_manager() == "pack":
        panel.pack_forget()
        boton.configure(text="⌄")

    else:
        panel.pack(fill="x", padx=5, pady=5)
        boton.configure(text="⌃")


# ==========================================
# ICONO
# ==========================================

try:
    icono = Image.open(IMG_DIR / "pintapp_oficial.png")
    icono.thumbnail((64, 64), Image.Resampling.LANCZOS)
    icono_tkinter = ImageTk.PhotoImage(icono)
    ventana.iconphoto(False, icono_tkinter)
except (FileNotFoundError, OSError) as error:
    print(f"No se encontro el icono de Pintapp: {error}")


# Aplicar la paleta oficial desde el primer arranque.
aplicar_tema("claro")

ventana.after(100, procesar_resultados_api)
ventana.after(150, iniciar_sesion_backend)

ventana.mainloop()