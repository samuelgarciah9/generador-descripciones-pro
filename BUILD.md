# Cómo generar el instalable para el usuario final

La app se distribuye como un **instalador de Windows** (`setup.exe`) hecho con
Inno Setup, que empaqueta la versión ya compilada de PySide6. El usuario final
**no** necesita Python ni instalar nada más.

## Requisitos (una sola vez, en la máquina que compila)

1. **Python 3.13** con las dependencias del proyecto:
   ```
   pip install -r requirements.txt
   pip install pyinstaller
   ```
2. **Inno Setup 6** (gratis): https://jrsoftware.org/isdl.php
   (instálalo con las opciones por defecto).

## Generar el instalador (cada vez que quieras una nueva versión)

Opción A — todo en un paso (recomendado):
```
powershell -ExecutionPolicy Bypass -File build_installer.ps1
```

Opción B — manual:
```
# 1) Empaquetar la app en carpeta (onedir)
pyinstaller --noconfirm --distpath dist_qt --workpath build_qt "Generador Descripciones Qt.spec"

# 2) Compilar el instalador
"C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer.iss
```

El instalador queda en:
```
installer_output\Instalar Generador de Descripciones 1.0.0.exe
```

Ese único archivo es lo que le pasas al usuario final (correo, red, USB).

## Qué hace el instalador

- Instala la app (por usuario, **sin pedir permisos de administrador**).
- Crea acceso directo en el **Menú Inicio** y, opcionalmente, en el **Escritorio**.
- Aparece en **"Agregar o quitar programas"** con su **desinstalador**.

## Publicar una nueva versión

1. Sube el número en `installer.iss`: `#define MyAppVersion "1.0.1"`.
2. Vuelve a compilar. **No cambies `AppId`**: así Windows reconoce que es una
   actualización de la misma app (reemplaza la anterior en vez de duplicarla).

## Notas

- **Icono propio (opcional):** coloca un `assets\app.ico` y descomenta las líneas
  `icon=...` en `Generador Descripciones Qt.spec` y `SetupIconFile=...` en
  `installer.iss`. Sin eso, usa el icono por defecto de Windows.
- **Antivirus:** los ejecutables de PyInstaller a veces generan falsos positivos.
  Firmar el instalador con un certificado de código (si la empresa tiene uno) lo
  elimina; es opcional.
- El idioma del instalador es español (`compiler:Languages\Spanish.isl`, incluido
  con Inno Setup 6).
