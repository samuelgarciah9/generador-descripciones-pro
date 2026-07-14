# Generador de Descripciones Pro

> Aplicación de escritorio en **Python + PySide6 (Qt)** que construye descripciones
> estandarizadas de materiales a partir de un archivo Excel/CSV, usando bloques
> configurables sin necesidad de programar.

<p>
  <img alt="Python" src="https://img.shields.io/badge/Python-3.10+-3776AB?logo=python&logoColor=white">
  <img alt="Qt" src="https://img.shields.io/badge/UI-PySide6%20(Qt)-41CD52?logo=qt&logoColor=white">
  <img alt="Tests" src="https://img.shields.io/badge/tests-pytest-0A9EDC?logo=pytest&logoColor=white">
  <img alt="Platform" src="https://img.shields.io/badge/Windows-instalador%20incluido-0078D6?logo=windows&logoColor=white">
</p>

---

## ¿Qué problema resuelve?

En muchos catálogos, la "descripción" de cada material se arma a mano concatenando
columnas, textos fijos y reglas condicionales. Es repetitivo, propenso a errores y
difícil de mantener consistente entre miles de filas.

**Generador de Descripciones Pro** convierte esa lógica en una *fórmula visual*
reutilizable: el usuario define una vez la secuencia de bloques, la aplica a todo el
archivo y exporta el resultado a Excel. La configuración se guarda como JSON para
reutilizarla o compartirla.

## Vista previa

![Generador de Descripciones Pro — modo claro](docs/screenshot-light.png)

<details>
<summary>Ver en modo oscuro 🌙</summary>

![Generador de Descripciones Pro — modo oscuro](docs/screenshot-dark.png)

</details>

> A la izquierda, el **constructor de bloques**; a la derecha, los **resultados**
> con validación (la fila resaltada supera el límite de 40 caracteres).
> _Datos de ejemplo ficticios._

---

## Características

- 🧱 **Constructor visual de bloques** — cuatro tipos de paso combinables:
  - `COL` — inserta el valor de una columna, con formato numérico opcional (decimales fijos).
  - `SEP` — texto separador o espacio literal.
  - `COND` (SI) — condición sobre una columna con operadores `=`, `>`, `<`, `>=`, `<=`,
    *inicia con*, *termina con* y *contiene*; devuelve un valor si se cumple y otro si no.
  - `SWITCH` (CAMBIAR) — mapea el valor de una columna a un resultado según casos,
    con valor por defecto y carga de casos en lote pegando texto.
- 🔗 **Referencias dinámicas** — los resultados de `COND`/`SWITCH` pueden apuntar a
  otra columna con la sintaxis `valor("Columna")` o `[Columna]`, no solo a texto fijo.
- 📥 **Importación flexible** — carga materiales desde **Excel (.xlsx)** o **CSV**, e
  importa configuraciones desde **JSON** o incluso desde **fórmulas de Excel** existentes.
- 📤 **Exportación a Excel** — agrega la columna `Descripcion_Generada` y descarga el resultado.
- ⚙️ **Configuración reutilizable** — guarda/carga toda la definición de pasos como JSON.
- 🧵 **Procesamiento en segundo plano** — el cálculo corre en un hilo con barra de
  progreso, manteniendo la interfaz fluida en archivos grandes.
- 🎨 **Temas claro/oscuro** con acento teal e iconos SVG tintables por tema.
- ✅ **Validación previa** — detecta columnas referenciadas que no existen en el archivo
  antes de procesar.

---

## Cómo funciona (ejemplo)

Dada una fila `{ "Familia": "TORNILLO", "Diámetro": "12.5", "Rosca": "MET" }` y esta
secuencia de bloques:

```
[COL Familia] · [SEP " "] · [COL Diámetro (Num: 1 dec)] · [SEP "mm "] · [SWITCH Rosca: MET→Métrica, UNC→Estándar]
```

el resultado es:

```
TORNILLO 12.5mm Métrica
```

La misma configuración se aplica a las miles de filas del archivo en un solo clic.

---

## Arquitectura

El proyecto separa la **lógica de dominio pura** de la **capa visual**, lo que permite
probar toda la funcionalidad sin instanciar la interfaz gráfica.

```
app/
├── domain/          # Lógica pura, sin dependencias de UI (100% testeable)
│   ├── processor.py #   evaluación de condiciones, referencias y armado de la descripción
│   └── steps.py     #   normalización, validación y display de los bloques
├── services/        # Entrada/salida y utilidades
│   ├── material_loader.py         # carga de Excel/CSV
│   ├── excel_exporter.py          # exportación de resultados
│   ├── excel_formula_importer.py  # import desde fórmulas de Excel
│   ├── config_io.py               # persistencia de configuración (JSON)
│   └── step_editor.py             # edición de pasos
└── ui_qt/           # Capa de presentación PySide6/Qt
    ├── main_window.py   # ventana principal (toolbar, resultados, menús)
    ├── step_builder.py  # constructor visual de bloques
    ├── models.py        # modelo de tabla + worker en hilo
    ├── style.py         # sistema de diseño (temas, acentos)
    └── icons.py         # iconos SVG inline
```

**Decisiones de diseño destacadas:**

- La lógica de negocio (`app/domain`) no importa Qt, por lo que es reutilizable y se
  cubre con pruebas unitarias rápidas.
- El procesamiento pesado se ejecuta en un *worker* en hilo separado con callback de
  progreso, evitando congelar la UI.
- La configuración es serializable a JSON, tratando las "fórmulas" como datos y no como código.

---

## Stack

| Área | Tecnología |
|------|------------|
| Lenguaje | Python 3.10+ |
| Interfaz | PySide6 (Qt for Python) |
| Temas | pyqtdarktheme-fork |
| Excel/CSV | openpyxl |
| Pruebas | pytest |
| Distribución | PyInstaller + Inno Setup (instalador de Windows) |

---

## Ejecutar en local

```bash
pip install -r requirements.txt
python run.py
```

## Pruebas

```bash
python -m pytest -q
```

La suite cubre el dominio (procesamiento, condiciones, referencias), los servicios
(config JSON, import de fórmulas, edición de pasos) y un *smoke test* de la UI Qt.

## Generar instalador de Windows

La app se distribuye como un **instalador que no requiere Python instalado**. Ver
**[BUILD.md](BUILD.md)** para el detalle. En resumen:

```powershell
powershell -ExecutionPolicy Bypass -File build_installer.ps1
# -> installer_output\Instalar Generador de Descripciones X.Y.Z.exe
```

---

## Sobre este proyecto

Herramienta desarrollada para automatizar la generación estandarizada de descripciones
de materiales. Este repositorio es una versión para portafolio, sin datos ni información
propietaria.

**Autor:** Samuel Garcia
