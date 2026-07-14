# -*- mode: python ; coding: utf-8 -*-
# Empaqueta la version PySide6 (run.py) en modo CARPETA (onedir): arranca mas
# rapido que el .exe unico y reduce los falsos positivos de antivirus. El
# resultado es dist_qt/Generador Descripciones/ (exe + dependencias), que es lo
# que empaqueta el instalador Inno Setup (installer.iss).
# Los hooks de PyInstaller para PySide6 recogen las librerias Qt automaticamente;
# aqui solo excluimos modulos Qt pesados que la app no usa.

QT_EXCLUDES = [
    'PySide6.QtWebEngineCore', 'PySide6.QtWebEngineWidgets', 'PySide6.QtWebEngine',
    'PySide6.QtQuick', 'PySide6.QtQml', 'PySide6.Qt3DCore', 'PySide6.Qt3DRender',
    'PySide6.QtMultimedia', 'PySide6.QtMultimediaWidgets', 'PySide6.QtCharts',
    'PySide6.QtDataVisualization', 'PySide6.QtBluetooth', 'PySide6.QtNetwork',
    'PySide6.QtPositioning', 'PySide6.QtSensors', 'PySide6.QtSerialPort',
    'customtkinter', 'tkinter',
]


a = Analysis(
    ['run.py'],
    pathex=[],
    binaries=[],
    datas=[],
    # qdarktheme se importa de forma perezosa dentro de style.apply_hybrid_theme
    # y QtSvg lo usa el helper de iconos: PyInstaller no los detecta solo.
    hiddenimports=['openpyxl', 'qdarktheme', 'PySide6.QtSvg'],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=QT_EXCLUDES,
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,          # onedir: las dependencias van en la carpeta (COLLECT)
    name='Generador Descripciones',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    # icon='assets/app.ico',        # (opcional) icono propio de la app
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='Generador Descripciones',
)
