# Instalador de Pintapp

## Resultado esperado

El instalador final se genera como `dist-installer\Pintapp_Setup.exe`. El asistente de Inno Setup muestra las condiciones de uso, instala la aplicación, crea el acceso directo y ofrece iniciarla al terminar.

## Requisitos de compilación

- Windows 10/11 de 64 bits.
- Python 3.14 de 64 bits.
- Inno Setup 6.
- Conexión a Internet durante la primera compilación para descargar dependencias.

## Compilar

Desde PowerShell, en la carpeta del proyecto:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\installer\build.ps1
```

El script crea un entorno virtual local, instala Pillow, OpenCV, MediaPipe y PyInstaller, genera la aplicación autónoma y llama a Inno Setup.

## Fuentes

Los ZIP originales están en `frontend\fonts`. Se revisaron sus archivos de licencia: Bombing limita la redistribución y exige contactar al autor antes de redistribuir; Morp Caps y Noctra Drip indican uso personal únicamente y requieren licencia comercial para uso comercial. Por ello, esos ZIP no se copian al instalador.

Cuando se tengan permisos de redistribución, colocar únicamente los archivos .ttf/.otf autorizados en `installer\licensed_fonts`. El instalador los copiará al perfil del usuario y registrará las fuentes en Windows. No colocar aquí fuentes sin licencia confirmada.

## Notas

- La aplicación utiliza un modelo de MediaPipe que descarga al primer uso en `%USERPROFILE%\.pintapp`.
- El ejecutable se empaqueta con sus dependencias; el equipo de destino no necesita instalar Python ni abrir una terminal.
- La primera versión instala la aplicación para todos los usuarios y requiere permisos de administrador.
