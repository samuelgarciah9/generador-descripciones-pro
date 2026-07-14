# Generador de Descripciones Pro

App de escritorio (PySide6) que arma descripciones de materiales a partir de un
CSV/XLSX, usando bloques configurables: columnas, textos separadores,
condiciones (SI) y switches (CAMBIAR). Importa y exporta configuraciones (JSON)
y formulas de Excel, y exporta los resultados a Excel.

## Estructura

- `run.py`: **ejecutable de la app** (interfaz PySide6).
- `app/ui_qt/`: capa visual PySide6.
  - `main_window.py`: ventana principal (toolbar, resultados, menus).
  - `step_builder.py`: constructor de bloques (COL / SEP / COND / SWITCH).
  - `models.py`: modelo de tabla + worker de procesamiento en hilo.
  - `style.py`: sistema de diseno (temas claro/oscuro, acento teal, hibrido con qdarktheme).
  - `icons.py`: iconos SVG inline tintables por tema.
- `app/domain/`: logica pura (`processor.py`, `steps.py`).
- `app/services/`: E/S y utilidades (carga de material, export Excel, import/export
  de config y de formulas de Excel, edicion de pasos).
- `tests/`: suite (dominio, servicios y smoke de la UI Qt).

## Ejecutar

```bash
pip install -r requirements.txt
python run.py
```

## Pruebas

```bash
python -m pytest -q
```

## Distribuir al usuario final

La app se entrega como un **instalador de Windows** (Inno Setup) que no requiere
Python. Ver **[BUILD.md](BUILD.md)** para el paso a paso. En resumen:

```powershell
powershell -ExecutionPolicy Bypass -File build_installer.ps1
# -> installer_output\Instalar Generador de Descripciones X.Y.Z.exe
```

Archivos relacionados: `Generador Descripciones Qt.spec` (empaquetado PyInstaller
en carpeta/onedir), `installer.iss` (script del instalador), `build_installer.ps1`.
