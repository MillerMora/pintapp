import tkinter as tk
from tkinter import messagebox, ttk
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen
from PIL import Image, ImageTk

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

carrito = []
panel_carro = None
contenido_carro = None
panel_carro_fijo = None
contenido_carro_fijo = None
ancho_carro = 0
posicion_x = 0
animacion_carro_id = None
modo_distribucion = None
catalogo_desplegado = False
ancho_catalogo_desplegable = 312
posicion_catalogo = 0
animacion_catalogo_id = None
modo_tema = "claro"
variable_modo_tema = tk.StringVar(value=modo_tema)

TEMAS = {
    "claro": {
        "fondo": "#eeeeee",
        "superficie": "white",
        "texto": "#222222",
        "camara": "#d3d3d3",
        "encabezado": "#333333",
        "columnas": "#cccccc",
        "acento": "magenta3",
    },
    "oscuro": {
        "fondo": "#202124",
        "superficie": "#303134",
        "texto": "#f1f3f4",
        "camara": "#18191a",
        "encabezado": "#171717",
        "columnas": "#424448",
        "acento": "#c2188b",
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
    tema = TEMAS[modo]
    fondos = {
        "#eeeeee": tema["fondo"],
        "#202124": tema["fondo"],
        "white": tema["superficie"],
        "#303134": tema["superficie"],
        "#d3d3d3": tema["camara"],
        "#18191a": tema["camara"],
        "#333333": tema["encabezado"],
        "#171717": tema["encabezado"],
        "#cccccc": tema["columnas"],
        "#424448": tema["columnas"],
    }

    def actualizar_widget(widget):
        fondo_actual = (
            str(widget.cget("bg")).lower()
            if "bg" in widget.keys()
            else ""
        )
        if isinstance(widget, tk.Frame):
            if not getattr(widget, "_preservar_color_fondo", False):
                widget.configure(
                    bg=fondos.get(fondo_actual, tema["superficie"])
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
            if fondo_actual in {"magenta3", "#c2188b"}:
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
    area_catalogo.configure(bg=tema["superficie"])
    actualizar_estilo_barra_catalogo(tema)
    menu_ajustes.configure(
        bg=tema["superficie"],
        fg=tema["texto"],
        activebackground=tema["columnas"],
        activeforeground=tema["texto"],
        selectcolor=tema["superficie"]
    )


# ==========================================
# FUNCIONES DEL CARRO DESPLEGABLE
# ==========================================

def agregar_carro(ropa):
    carrito.append({
        "nombre": ropa,
        "estado": None
    })

    if contenido_carro is not None or contenido_carro_fijo is not None:
        refrescar_carro()


def cambiar_estado(indice, estado):
    carrito[indice]["estado"] = estado
    refrescar_carro()


def eliminar_ropa(indice):
    carrito.pop(indice)
    refrescar_carro()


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
    camaras = []
    for indice in range(10):
        captura = cv2.VideoCapture(indice, cv2.CAP_DSHOW)
        if captura.isOpened():
            camaras.append(indice)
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

    if cv2 is None or mp is None:
        messagebox.showerror(
            "Dependencias faltantes",
            "Instala las dependencias del proyecto con:\n"
            "uv sync"
        )
        return

    camaras = detectar_camaras()
    if not camaras:
        messagebox.showerror(
            "Cámara no disponible",
            "No se detectó ninguna cámara disponible."
        )
        return

    indice_camara = seleccionar_camara(camaras)
    if indice_camara is None:
        return

    boton_camara.config(text="CANCELAR")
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
    except (OSError, RuntimeError, ValueError) as error:
        detener_camara()
        messagebox.showerror("MediaPipe no disponible", str(error))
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
    boton_camara.config(text="DETENER CÁMARA")
    texto_camara.config(image="", text="")
    actualizar_camara()


def detener_camara():
    global captura_camara, detector_pose, camara_activa, imagen_camara
    global temporizador_camara_id

    if temporizador_camara_id is not None:
        ventana.after_cancel(temporizador_camara_id)
        temporizador_camara_id = None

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
    boton_camara.config(text="CAMARA")


def alternar_camara():
    if camara_activa:
        detener_camara()
    elif temporizador_camara_id is not None:
        detener_camara()
    else:
        iniciar_camara()


def actualizar_camara():
    global imagen_camara, marca_tiempo_camara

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

    imagen = Image.fromarray(frame_rgb)
    ancho = max(int(camara.winfo_width() * 0.9), 1)
    alto = max(int(camara.winfo_height() * 0.9), 1)
    imagen.thumbnail((ancho, alto), Image.Resampling.LANCZOS)
    imagen_camara = ImageTk.PhotoImage(imagen)
    texto_camara.config(image=imagen_camara, text="")
    ventana.after(15, actualizar_camara)


def refrescar_carro():
    for contenido in (contenido_carro, contenido_carro_fijo):
        if contenido is None:
            continue

        for elemento in contenido.winfo_children():
            elemento.destroy()

        for indice, ropa in enumerate(carrito):
            fila = tk.Frame(
                contenido,
                bg=color_tema("fondo"),
                pady=8
            )
            fila.pack(fill="x", padx=10, pady=4)

            fila.grid_columnconfigure(0, weight=1)
            fila.grid_columnconfigure(1, minsize=45)
            fila.grid_columnconfigure(2, minsize=45)
            fila.grid_columnconfigure(3, minsize=40)

            nombre = tk.Label(
                fila,
                text=ropa["nombre"],
                bg=color_tema("fondo"),
                fg=color_tema("texto"),
                anchor="w",
                width=16,
                font=("Arial", 10)
            )
            nombre.grid(row=0, column=0, sticky="ew", padx=5)

            tk.Button(
                fila,
                text="✓",
                width=3,
                bg=(
                    "#a8dfae"
                    if ropa["estado"] == "aprobado"
                    else color_tema("superficie")
                ),
                fg=color_tema("texto"),
                command=lambda i=indice: cambiar_estado(i, "aprobado")
            ).grid(row=0, column=1, padx=2)

            tk.Button(
                fila,
                text="X",
                width=3,
                bg=(
                    "#efa3a3"
                    if ropa["estado"] == "rechazado"
                    else color_tema("superficie")
                ),
                fg=color_tema("texto"),
                command=lambda i=indice: cambiar_estado(i, "rechazado")
            ).grid(row=0, column=2, padx=2)

            tk.Button(
                fila,
                text="-",
                width=3,
                bg=color_tema("superficie"),
                fg=color_tema("texto"),
                command=lambda i=indice: eliminar_ropa(i)
            ).grid(row=0, column=3, padx=2)


def crear_columnas_carro(parent):
    columnas = tk.Frame(parent, bg=color_tema("columnas"))
    columnas.pack(fill="x", padx=10, pady=5)

    columnas.grid_columnconfigure(0, weight=1)
    columnas.grid_columnconfigure(1, minsize=45)
    columnas.grid_columnconfigure(2, minsize=45)
    columnas.grid_columnconfigure(3, minsize=40)

    tk.Label(
        columnas,
        text="PRENDA",
        bg=color_tema("columnas"),
        fg=color_tema("texto"),
        font=("Arial", 9, "bold"),
        anchor="w"
    ).grid(row=0, column=0, sticky="ew", padx=5)

    for columna, texto in enumerate(("OK", "NO", "DEL"), start=1):
        tk.Label(
            columnas,
            text=texto,
            bg=color_tema("columnas"),
            fg=color_tema("texto")
        ).grid(row=0, column=columna)


def crear_panel_carro_fijo(parent):
    panel = tk.Frame(
        parent,
        bg=color_tema("superficie"),
        bd=1,
        relief="solid",
        width=310
    )
    panel.pack_propagate(False)

    tk.Label(
        panel,
        text="CARRO / LISTA DE ROPA",
        bg=color_tema("encabezado"),
        fg="white",
        font=("Arial", 13, "bold")
    ).pack(fill="x", padx=8, pady=8)

    crear_columnas_carro(panel)

    contenido = tk.Frame(panel, bg=color_tema("superficie"))
    contenido.pack(fill="both", expand=True)

    tk.Button(
        panel,
        text="CONFIRMAR ROPA A COMPRAR",
        bg=color_tema("acento"),
        fg="white",
        font=("Arial", 10, "bold"),
        command=lambda: print("Ropa confirmada:", carrito)
    ).pack(fill="x", padx=10, pady=10)

    return panel, contenido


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
        width=ancho_carro,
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
        width=ancho_carro,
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

    ventana.update_idletasks()

    ancho_carro = int(ventana.winfo_width() * 0.40)
    posicion_x = -ancho_carro

    # Panel integrado en la ventana principal, sin transparencia global.
    panel_carro = tk.Frame(
        ventana,
        bg=color_tema("superficie"),
        bd=1,
        relief="solid"
    )
    panel_carro.place(
        x=posicion_x,
        y=0,
        width=ancho_carro,
        relheight=1
    )
    panel_carro.lift()

    # Encabezado
    encabezado = tk.Frame(panel_carro, bg=color_tema("encabezado"))
    encabezado.pack(fill="x")

    tk.Label(
        encabezado,
        text="CARRO / LISTA DE ROPA",
        bg=color_tema("encabezado"),
        fg="white",
        font=("Arial", 15, "bold")
    ).pack(side="left", padx=15, pady=15)

    tk.Button(
        encabezado,
        text="X",
        bg=color_tema("encabezado"),
        fg="white",
        command=cerrar_carro
    ).pack(side="right", padx=15)

    crear_columnas_carro(panel_carro)

    # Contenido de la lista
    contenido_carro = tk.Frame(
        panel_carro,
        bg=color_tema("superficie")
    )
    contenido_carro.pack(fill="both", expand=True)

    refrescar_carro()

    tk.Button(
        panel_carro,
        text="CONFIRMAR ROPA A COMPRAR",
        bg=color_tema("acento"),
        fg="white",
        font=("Arial", 11, "bold"),
        command=lambda: print("Ropa confirmada:", carrito)
    ).pack(fill="x", padx=10, pady=15)

    # Animacion horizontal dentro de la aplicacion
    deslizar_abrir(posicion_x)


ventana.bind("<Button-1>", cerrar_carro_si_hace_clic_fuera, add="+")


# ==========================================
# ENCABEZADO PRINCIPAL
# ==========================================

encabezado = tk.Frame(ventana, bg="#eeeeee")
encabezado.pack(fill="x", padx=15, pady=10)

barra_superior = tk.Frame(encabezado, bg="#eeeeee")
barra_superior.pack(fill="x")

boton_carro = tk.Button(
    barra_superior,
    text="☰ CARRO / LISTA",
    font=("Arial", 11, "bold"),
    command=abrir_carro
)
boton_carro.pack(side="left")

boton_catalogo = tk.Button(
    barra_superior,
    text="CATÁLOGO",
    font=("Arial", 11, "bold"),
    command=lambda: alternar_catalogo()
)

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


boton_ajustes = tk.Button(
    barra_superior,
    text="⚙ Ajustes",
    command=abrir_ajustes
)
boton_ajustes.pack(side="right")

try:
    logo = Image.open(IMG_DIR / "Pintapp_TXT.png")
    logo.thumbnail((360, 100), Image.Resampling.LANCZOS)
    logo_tk = ImageTk.PhotoImage(logo)
    etiqueta_logo = tk.Label(
        encabezado,
        image=logo_tk,
        bg="#eeeeee"
    )
    etiqueta_logo.image = logo_tk
    etiqueta_logo.pack(side="top")
except (FileNotFoundError, OSError) as error:
    print(f"No se pudo cargar el logo de Pintapp: {error}")
    tk.Label(
        encabezado,
        text="Pintapp",
        bg="#eeeeee",
        font=("Arial", 24, "bold")
    ).pack(side="top")


# ==========================================
# CONTENEDOR PRINCIPAL
# ==========================================

principal = tk.Frame(ventana, bg="#eeeeee")
principal.pack(fill="both", expand=True, padx=10, pady=10)

panel_carro_fijo, contenido_carro_fijo = crear_panel_carro_fijo(principal)


# ==========================================
# CAMARA / CENTRO
# ==========================================

centro = tk.Frame(
    principal,
    bg="white",
    bd=2,
    relief="solid"
)

centro.pack(side="left", fill="both", expand=True, padx=5)

tk.Label(
    centro,
    text="DETECCION DE POSE",
    bg="white",
    font=("Arial", 14, "bold")
).pack(pady=15)

boton_camara = tk.Button(
    centro,
    text="CAMARA",
    bg="magenta3",
    fg="white",
    font=("Arial", 14, "bold"),
    command=alternar_camara
)
boton_camara.pack(side="bottom", pady=10)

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
    detener_camara()
    ventana.destroy()


ventana.protocol("WM_DELETE_WINDOW", cerrar_aplicacion)


# ==========================================
# CATALOGO DE ROPA
# ==========================================

catalogo = tk.Frame(
    principal,
    bg="white",
    bd=2,
    relief="solid",
    width=312
)

catalogo.pack_propagate(False)

encabezado_catalogo = tk.Frame(catalogo, bg="white")
encabezado_catalogo.pack(fill="x")

tk.Label(
    encabezado_catalogo,
    text="CATALOGO DE ROPA",
    bg="white",
    font=("Arial", 14, "bold")
).pack(pady=15)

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
area_catalogo.grid_columnconfigure(1, minsize=barra_catalogo.winfo_reqwidth())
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
        barra_catalogo.grid(row=0, column=1, sticky="ns")
    else:
        barra_catalogo.grid_remove()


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


# Prendas y colores de prototipo

ropas = {
    "Camisas": [
        ("Camisa blanca", "#eeeeee"),
        ("Camisa negra", "#333333"),
        ("Camisa azul", "#547da8")
    ],

    "Camisetas": [
        ("Camiseta blanca", "#eeeeee"),
        ("Camiseta negra", "#333333")
    ],

    "Chaquetas": [
        ("Chaqueta cuero", "#49352c"),
        ("Chaqueta jean", "#547da8")
    ],

    "Pantalones": [
        ("Jean", "#416b99"),
        ("Pantalon negro", "#333333"),
        ("Pantalon beige", "#c9ad83")
    ],

    "Zapatos": [
        ("Tenis", "#eeeeee"),
        ("Botas", "#49352c")
    ]
}


def desplegar_categoria(boton, panel):

    if panel.winfo_manager() == "pack":
        panel.pack_forget()
        boton.config(text="▼")

    else:
        panel.pack(fill="x", padx=5, pady=5)
        boton.config(text="▲")


for categoria, prendas in ropas.items():

    bloque = tk.Frame(contenido_catalogo, bg="white")
    bloque.pack(fill="x", padx=10, pady=5)

    # Nombre de categoria
    fila = tk.Frame(bloque, bg="white")
    fila.pack(fill="x")

    etiqueta_categoria = tk.Label(
        fila,
        text=categoria,
        bg="white",
        font=("Arial", 11, "bold"),
        cursor="hand2"
    )
    etiqueta_categoria.pack(side="left")

    # Panel de prendas debajo del nombre
    panel = tk.Frame(bloque, bg="#eeeeee")

    boton = tk.Button(
        fila,
        text="▼",
        command=lambda b=None, p=None: None
    )

    boton.pack(side="right")

    boton.config(
        command=lambda b=boton, p=panel:
        desplegar_categoria(b, p)
    )

    fila.configure(cursor="hand2")
    fila.bind(
        "<Button-1>",
        lambda _evento, b=boton, p=panel: desplegar_categoria(b, p)
    )
    etiqueta_categoria.bind(
        "<Button-1>",
        lambda _evento, b=boton, p=panel: desplegar_categoria(b, p)
    )

    # Cuadros horizontales de prendas
    for nombre, color in prendas:

        tarjeta = tk.Frame(
            panel,
            bg="white",
            bd=1,
            relief="solid"
        )

        tarjeta.pack(side="left", padx=4, pady=5)

        # Prototipo visual de la prenda
        muestra = tk.Frame(
            tarjeta,
            bg=color,
            width=55,
            height=55
        )
        muestra._preservar_color_fondo = True

        muestra.pack(padx=5, pady=5)
        muestra.pack_propagate(False)

        tk.Label(
            tarjeta,
            text=nombre,
            bg="white",
            font=("Arial", 7),
            wraplength=65
        ).pack(pady=3)

        tk.Button(
            tarjeta,
            text="Agregar",
            font=("Arial", 8),
            command=lambda n=nombre: agregar_carro(n)
        ).pack(pady=3)


def abrir_catalogo():
    global catalogo_desplegado, ancho_catalogo_desplegable
    global posicion_catalogo

    if modo_distribucion != "compacto" or catalogo_desplegado:
        return

    principal.update_idletasks()
    ancho_principal = max(principal.winfo_width(), 1)
    ancho_catalogo_desplegable = min(312, ancho_principal)
    posicion_catalogo = ancho_principal
    catalogo.place(
        x=posicion_catalogo,
        y=0,
        width=ancho_catalogo_desplegable,
        relheight=1
    )
    catalogo.lift()
    catalogo_desplegado = True
    deslizar_abrir_catalogo()


def deslizar_abrir_catalogo():
    global posicion_catalogo, animacion_catalogo_id

    ancho_principal = principal.winfo_width()
    destino = max(ancho_principal - ancho_catalogo_desplegable, 0)
    posicion_catalogo = max(posicion_catalogo - 30, destino)
    catalogo.place_configure(
        x=posicion_catalogo,
        width=ancho_catalogo_desplegable,
        relheight=1
    )

    if posicion_catalogo > destino:
        animacion_catalogo_id = ventana.after(
            10,
            deslizar_abrir_catalogo
        )
    else:
        animacion_catalogo_id = None


def cerrar_catalogo():
    global animacion_catalogo_id

    if not catalogo_desplegado:
        return

    if animacion_catalogo_id is not None:
        ventana.after_cancel(animacion_catalogo_id)
        animacion_catalogo_id = None

    deslizar_cerrar_catalogo()


def deslizar_cerrar_catalogo():
    global posicion_catalogo, animacion_catalogo_id, catalogo_desplegado

    posicion_catalogo = min(
        posicion_catalogo + 30,
        principal.winfo_width()
    )
    catalogo.place_configure(
        x=posicion_catalogo,
        width=ancho_catalogo_desplegable,
        relheight=1
    )

    if posicion_catalogo < principal.winfo_width():
        animacion_catalogo_id = ventana.after(
            10,
            deslizar_cerrar_catalogo
        )
    else:
        catalogo.place_forget()
        catalogo_desplegado = False
        animacion_catalogo_id = None


def alternar_catalogo():
    if catalogo_desplegado:
        cerrar_catalogo()
    else:
        abrir_catalogo()


def cerrar_catalogo_si_hace_clic_fuera(evento):
    if modo_distribucion != "compacto" or not catalogo_desplegado:
        return

    widget = evento.widget
    while widget is not None:
        if widget in (catalogo, boton_catalogo):
            return
        widget = getattr(widget, "master", None)

    cerrar_catalogo()


def ocultar_paneles_desplegables():
    global animacion_carro_id, animacion_catalogo_id
    global catalogo_desplegado

    if animacion_carro_id is not None:
        ventana.after_cancel(animacion_carro_id)
        animacion_carro_id = None
    if panel_carro is not None:
        finalizar_cierre()

    if animacion_catalogo_id is not None:
        ventana.after_cancel(animacion_catalogo_id)
        animacion_catalogo_id = None
    catalogo.place_forget()
    catalogo_desplegado = False


def ajustar_distribucion(evento=None):
    global modo_distribucion, posicion_catalogo, ancho_catalogo_desplegable

    if evento is not None and evento.widget is not ventana:
        return

    ancho_ventana = (
        evento.width
        if evento is not None
        else ventana.winfo_width()
    )
    if ancho_ventana >= 1450:
        nuevo_modo = "amplio"
    elif ancho_ventana >= 1000:
        nuevo_modo = "medio"
    else:
        nuevo_modo = "compacto"

    if nuevo_modo == modo_distribucion:
        if nuevo_modo == "compacto" and catalogo_desplegado:
            ancho_principal = max(principal.winfo_width(), 1)
            ancho_catalogo_desplegable = min(312, ancho_principal)
            if animacion_catalogo_id is None:
                posicion_catalogo = (
                    ancho_principal - ancho_catalogo_desplegable
                )
            catalogo.place_configure(
                x=min(posicion_catalogo, ancho_principal),
                width=ancho_catalogo_desplegable,
                relheight=1
            )
        return

    ocultar_paneles_desplegables()
    modo_distribucion = nuevo_modo

    if nuevo_modo == "amplio":
        panel_carro_fijo.pack(
            side="left",
            fill="y",
            padx=5,
            before=centro
        )
        centro.pack_configure(side="left", fill="both", expand=True)
        catalogo.pack(side="right", fill="y", padx=5)
        boton_carro.pack_forget()
        boton_catalogo.pack_forget()
    elif nuevo_modo == "medio":
        panel_carro_fijo.pack_forget()
        centro.pack_configure(side="left", fill="both", expand=True)
        catalogo.pack(side="right", fill="y", padx=5)
        boton_carro.pack(side="left")
        boton_catalogo.pack_forget()
    else:
        panel_carro_fijo.pack_forget()
        centro.pack_configure(side="left", fill="both", expand=True)
        catalogo.pack_forget()
        boton_carro.pack(side="left")
        boton_catalogo.pack(side="left", padx=5)


ventana.bind("<Configure>", ajustar_distribucion, add="+")
ventana.bind("<Button-1>", cerrar_catalogo_si_hace_clic_fuera, add="+")
ventana.after_idle(ajustar_distribucion)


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


ventana.mainloop()