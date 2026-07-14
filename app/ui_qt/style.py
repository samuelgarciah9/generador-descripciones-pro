"""Sistema de diseño de la UI Qt: paletas (clara/oscura), tipografía y QSS.

Acento teal, densidad cómoda. `build_stylesheet(theme)` devuelve la hoja de
estilos completa para el tema pedido ("light" | "dark"). El resto de la app usa
objectName para aplicar variantes (Title, Section, Primary, Danger, etc.).

Además expone helpers de profundidad que QSS no cubre:
- `apply_shadow(widget, theme)`  -> sombra suave para tarjetas (elevación).
- `apply_theme(window, theme)`   -> aplica hoja + refresca sombras registradas.
"""

from PySide6.QtWidgets import QGraphicsDropShadowEffect
from PySide6.QtGui import QColor
from PySide6.QtCore import Qt

# --- Escala base (densidad cómoda) ---------------------------------------
FONT_FAMILY = "Segoe UI"
RADIUS_CARD = 16
RADIUS_CTRL = 10
CTRL_MIN_H = 38          # altura mínima de inputs y botones
TABLE_ROW_H = 34


LIGHT = {
    "bg": "#eef1f6",
    "surface": "#ffffff",
    "surface_2": "#f1f5f9",
    "surface_3": "#e5ebf2",
    "border": "#e4e9f0",
    "border_strong": "#cdd6e2",
    "text": "#0f172a",
    "muted": "#64748b",
    "faint": "#94a3b8",
    "accent": "#0d9488",
    "accent_hover": "#0f766e",
    "accent_pressed": "#115e59",
    "accent_soft": "#d3f5ef",
    "accent_text": "#ffffff",
    "danger": "#dc2626",
    "danger_hover": "#b91c1c",
    "warning": "#b45309",
    "success": "#059669",        # esmeralda: puente entre el teal de marca y el verde
    "success_hover": "#047857",
    "alt_row": "#f6f8fb",
    "selection": "#d3f5ef",
    "selection_text": "#0b3f39",
    "grid": "#eef2f7",
    "shadow": (15, 23, 42, 38),      # rgba de la sombra de tarjeta
}

DARK = {
    "bg": "#0a1120",
    "surface": "#151f36",
    "surface_2": "#1c2941",
    "surface_3": "#243350",
    "border": "#28374f",
    "border_strong": "#38496380",
    "text": "#e8eef7",
    "muted": "#9fb0c6",
    "faint": "#6b7d97",
    "accent": "#14b8a6",
    "accent_hover": "#2dd4bf",
    "accent_pressed": "#0d9488",
    "accent_soft": "#123f3b",
    "accent_text": "#04211d",
    "danger": "#ef4444",
    "danger_hover": "#f87171",
    "warning": "#f59e0b",
    "success": "#10b981",        # esmeralda (armoniza con el teal en oscuro)
    "success_hover": "#34d399",
    "alt_row": "#18233c",
    "selection": "#123f3b",
    "selection_text": "#c7f5ee",
    "grid": "#22304a",
    "shadow": (0, 0, 0, 120),
}

THEMES = {"light": LIGHT, "dark": DARK}


def palette(theme: str = "light") -> dict:
    return THEMES.get(theme, LIGHT)


# --- Profundidad (QSS no soporta box-shadow) -----------------------------
def apply_shadow(widget, theme: str = "light", *, blur: int = 34, y: int = 8):
    """Aplica una sombra suave a un widget (tarjetas). Idempotente por widget.

    Reutiliza el mismo QGraphicsDropShadowEffect si ya existe, para que
    `apply_theme` pueda re-teñirlo al cambiar de tema sin duplicar efectos.
    """
    r, g, b, a = palette(theme)["shadow"]
    eff = widget.graphicsEffect()
    if not isinstance(eff, QGraphicsDropShadowEffect):
        eff = QGraphicsDropShadowEffect(widget)
        widget.setGraphicsEffect(eff)
    eff.setBlurRadius(blur)
    eff.setXOffset(0)
    eff.setYOffset(y)
    eff.setColor(QColor(r, g, b, a))
    widget.setProperty("_hasShadow", True)
    return eff


def _refresh_shadows(window, theme: str):
    """Re-tiñe las sombras ya registradas con la paleta del tema activo."""
    for w in window.findChildren(object):
        try:
            if w.property("_hasShadow"):
                apply_shadow(w, theme)
        except (AttributeError, RuntimeError):
            continue


def apply_theme(window, theme: str):
    """Aplica el QSS propio (sin librería) y refresca las sombras.

    Camino "a medida" puro. Se conserva como alternativa/fallback; la app usa
    `apply_hybrid_theme`.
    """
    window.setStyleSheet(build_stylesheet(theme))
    _refresh_shadows(window, theme)


# --- Híbrido: qdarktheme (base) + capa de identidad propia ---------------
# Neutrales afinados para combinar con las superficies de qdarktheme (que son
# grises, no azuladas como LIGHT/DARK). Solo se usan en el overlay.
HYBRID_NEUTRALS = {
    "light": {"card": "#ffffff", "border": "#dadce0", "muted": "#5f6368", "faint": "#80868b"},
    "dark":  {"card": "#232629", "border": "#3a3d41", "muted": "#9aa0a6", "faint": "#7a7f85"},
}


def build_overlay_qss(theme: str = "dark") -> str:
    """Capa QSS que reimpone la identidad (teal, tipografía, variantes) SOBRE
    el tema de qdarktheme. Solo toca `objectName`/estados propios; el resto de
    widgets los sigue vistiendo qdarktheme.

    Nota: Qt QSS no soporta `text-transform` ni `letter-spacing`; la jerarquía
    se logra solo con tamaño, peso y color.
    """
    p = palette(theme)
    n = HYBRID_NEUTRALS.get(theme, HYBRID_NEUTRALS["dark"])
    return f"""
    /* Fuente base homologada en toda la app */
    * {{ font-family: 'Segoe UI', 'Segoe UI Variable', system-ui; }}

    QFrame#Card {{
        background-color: {n['card']};
        border: 1px solid {n['border']};
        border-radius: {RADIUS_CARD}px;
    }}

    /* ---- Escala tipográfica ---- */
    QLabel#Title {{ font-size: 24px; font-weight: 800; }}
    QLabel#Subtitle {{ font-size: 13px; font-weight: 500; color: {n['muted']}; }}
    QLabel#Section {{ font-size: 13px; font-weight: 800; color: {p['accent']}; }}
    QLabel#Muted {{ color: {n['muted']}; font-size: 13px; }}
    QLabel#Warning {{ color: {p['warning']}; font-size: 13px; font-weight: 600; }}
    QLabel#Section, QLabel#Muted, QLabel#Subtitle, QLabel#Title, QLabel#Warning {{ background: transparent; }}

    /* ---- Botones de acción (misma altura, radio y peso) ---- */
    QPushButton#Primary, QPushButton#Success, QPushButton#Danger {{
        border: none; font-weight: 700; font-size: 13px;
        padding: 10px 20px; border-radius: {RADIUS_CTRL}px;
    }}
    QPushButton#Primary {{ background-color: {p['accent']}; color: {p['accent_text']}; }}
    QPushButton#Primary:hover {{ background-color: {p['accent_hover']}; color: {p['accent_text']}; }}
    QPushButton#Primary:pressed {{ background-color: {p['accent_pressed']}; }}
    QPushButton#Primary:disabled {{ background-color: {n['border']}; color: {n['faint']}; }}
    QPushButton#Success {{ background-color: {p['success']}; color: #ffffff; }}
    QPushButton#Success:hover {{ background-color: {p['success_hover']}; color: #ffffff; }}
    QPushButton#Danger {{ background-color: {p['danger']}; color: #ffffff; }}
    QPushButton#Danger:hover {{ background-color: {p['danger_hover']}; color: #ffffff; }}

    QPushButton#Ghost {{
        background-color: transparent; border: 1px solid {n['border']};
        color: {n['muted']}; font-weight: 600; border-radius: {RADIUS_CTRL}px;
        padding: 8px 16px;
    }}
    QPushButton#Ghost:hover {{ background-color: {p['accent_soft']}; border-color: {p['accent']}; color: {p['accent']}; }}

    /* Chip de acento sutil (p.ej. "+ Espacio") */
    QPushButton#Accent {{
        background-color: {p['accent_soft']}; color: {p['accent']};
        border: 1px solid transparent; border-radius: {RADIUS_CTRL}px;
        font-weight: 700; padding: 7px 14px;
    }}
    QPushButton#Accent:hover {{ background-color: {p['accent']}; color: {p['accent_text']}; }}

    /* Handle plegable: discreto, solo se enciende al pasar el mouse */
    QPushButton#Handle {{
        background-color: transparent; border: none;
        border-radius: {RADIUS_CTRL}px; padding: 0px;
    }}
    QPushButton#Handle:hover {{ background-color: {p['accent_soft']}; }}

    /* Pestañas: tipografía homologada, ancho repartido (ver step_builder) */
    QTabBar::tab {{ font-size: 12px; }}

    /* ---- Estados de validación / progreso ---- */
    QLineEdit[invalid="true"], QComboBox[invalid="true"] {{ border: 2px solid {p['danger']}; }}
    QProgressBar {{ border: none; border-radius: 4px; }}
    QProgressBar::chunk {{ background-color: {p['accent']}; border-radius: 4px; }}
    """


def apply_hybrid_theme(window, theme: str = "dark"):
    """Tema definitivo: base coherente de qdarktheme + acentos teal propios.

    qdarktheme se aplica a nivel de QApplication y le concatenamos el overlay
    de identidad vía `additional_qss`. El window no lleva QSS propio (por eso
    lo limpiamos) para no tapar la librería. Las sombras se re-tiñen aparte.
    """
    import qdarktheme

    p = palette(theme)
    qdarktheme.setup_theme(
        theme,
        corner_shape="rounded",
        custom_colors={"primary": p["accent"]},
        additional_qss=build_overlay_qss(theme),
    )
    window.setStyleSheet("")  # el tema vive a nivel de aplicación
    _refresh_shadows(window, theme)


def build_stylesheet(theme: str = "light") -> str:
    p = palette(theme)
    return f"""
    * {{ font-family: '{FONT_FAMILY}'; }}

    QMainWindow, QDialog {{ background-color: {p['bg']}; }}
    QWidget {{ color: {p['text']}; font-size: 14px; }}
    QToolTip {{
        background-color: {p['surface']}; color: {p['text']};
        border: 1px solid {p['border_strong']}; padding: 6px 9px; border-radius: 8px;
    }}

    /* ---- Tarjetas y textos ---- */
    QFrame#Card {{
        background-color: {p['surface']};
        border: 1px solid {p['border']};
        border-radius: {RADIUS_CARD}px;
    }}
    QLabel#Title {{ font-size: 23px; font-weight: 700; letter-spacing: 0.2px; }}
    QLabel#Subtitle {{ font-size: 13px; color: {p['muted']}; }}
    QLabel#Section {{
        font-size: 12px; font-weight: 700; color: {p['faint']};
        letter-spacing: 1.2px; text-transform: uppercase;
    }}
    QLabel#Muted {{ color: {p['muted']}; font-size: 13px; }}
    QLabel#Warning {{ color: {p['warning']}; font-size: 13px; }}

    /* ---- Botones ---- */
    QPushButton {{
        background-color: {p['surface']};
        color: {p['text']};
        border: 1px solid {p['border_strong']};
        border-radius: {RADIUS_CTRL}px;
        padding: 9px 16px;
        min-height: {CTRL_MIN_H - 20}px;
        font-weight: 600;
    }}
    QPushButton:hover {{
        background-color: {p['surface_2']};
        border-color: {p['accent']};
        color: {p['accent']};
    }}
    QPushButton:pressed {{ background-color: {p['surface_3']}; }}
    QPushButton:disabled {{
        color: {p['faint']}; border-color: {p['border']};
        background-color: {p['surface_2']};
    }}

    QPushButton#Primary {{
        background-color: {p['accent']}; color: {p['accent_text']};
        border: none; font-weight: 700; padding: 10px 22px;
    }}
    QPushButton#Primary:hover {{ background-color: {p['accent_hover']}; color: {p['accent_text']}; }}
    QPushButton#Primary:pressed {{ background-color: {p['accent_pressed']}; }}
    QPushButton#Primary:disabled {{ background-color: {p['border_strong']}; color: {p['surface']}; }}

    QPushButton#Danger {{ background-color: {p['danger']}; color: white; border: none; }}
    QPushButton#Danger:hover {{ background-color: {p['danger_hover']}; color: white; }}
    QPushButton#Success {{ background-color: {p['success']}; color: white; border: none; }}
    QPushButton#Success:hover {{ background-color: {p['success_hover']}; color: white; }}
    QPushButton#Ghost {{
        background-color: transparent; border: 1px solid {p['border_strong']};
        color: {p['muted']}; font-weight: 600;
    }}
    QPushButton#Ghost:hover {{
        background-color: {p['accent_soft']}; border-color: {p['accent']}; color: {p['accent']};
    }}

    /* ---- Campos ---- */
    QLineEdit, QComboBox, QSpinBox, QPlainTextEdit {{
        background-color: {p['surface']};
        border: 1px solid {p['border_strong']};
        border-radius: {RADIUS_CTRL}px;
        padding: 8px 12px;
        min-height: {CTRL_MIN_H - 18}px;
        selection-background-color: {p['accent']};
        selection-color: {p['accent_text']};
    }}
    QLineEdit:hover, QComboBox:hover, QSpinBox:hover, QPlainTextEdit:hover {{
        border-color: {p['faint']};
    }}
    QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QPlainTextEdit:focus {{
        border: 2px solid {p['accent']};
        padding: 7px 11px;
    }}
    QLineEdit::placeholder, QPlainTextEdit::placeholder {{ color: {p['faint']}; }}
    QLineEdit:disabled, QComboBox:disabled {{ color: {p['faint']}; background-color: {p['surface_2']}; }}
    /* Estado de validación: setProperty("invalid", True) + polish */
    QLineEdit[invalid="true"], QComboBox[invalid="true"] {{
        border: 2px solid {p['danger']}; padding: 7px 11px;
    }}
    QComboBox::drop-down {{ border: none; width: 26px; }}
    QComboBox::down-arrow {{ width: 10px; height: 10px; }}
    QComboBox QAbstractItemView {{
        background-color: {p['surface']};
        border: 1px solid {p['border_strong']};
        border-radius: {RADIUS_CTRL}px;
        padding: 4px;
        selection-background-color: {p['accent_soft']};
        selection-color: {p['accent']};
        outline: none;
    }}
    QCheckBox {{ spacing: 8px; }}
    QCheckBox::indicator {{
        width: 18px; height: 18px; border-radius: 5px;
        border: 1px solid {p['border_strong']}; background: {p['surface']};
    }}
    QCheckBox::indicator:hover {{ border-color: {p['accent']}; }}
    QCheckBox::indicator:checked {{ background: {p['accent']}; border-color: {p['accent']}; }}

    /* ---- Pestañas ---- */
    QTabWidget::pane {{
        border: 1px solid {p['border']};
        border-radius: {RADIUS_CTRL}px;
        background-color: {p['surface']};
        top: -1px;
    }}
    QTabBar::tab {{
        background: transparent;
        color: {p['muted']};
        padding: 9px 16px;
        margin-right: 4px;
        border: none;
        border-bottom: 2px solid transparent;
        font-weight: 600;
    }}
    QTabBar::tab:selected {{ color: {p['accent']}; border-bottom: 2px solid {p['accent']}; }}
    QTabBar::tab:hover:!selected {{ color: {p['text']}; }}

    /* ---- Listas y tablas ---- */
    QListWidget {{
        background-color: {p['surface']};
        border: 1px solid {p['border']};
        border-radius: {RADIUS_CTRL}px;
        padding: 4px;
        outline: none;
    }}
    QListWidget::item {{ padding: 8px 10px; border-radius: 8px; }}
    QListWidget::item:hover {{ background-color: {p['surface_2']}; }}
    QListWidget::item:selected {{ background-color: {p['selection']}; color: {p['selection_text']}; }}

    QTableView {{
        background-color: {p['surface']};
        alternate-background-color: {p['alt_row']};
        border: 1px solid {p['border']};
        border-radius: {RADIUS_CTRL}px;
        gridline-color: {p['grid']};
        selection-background-color: {p['selection']};
        selection-color: {p['selection_text']};
        outline: none;
    }}
    QTableView::item {{ padding: 2px 6px; }}
    QHeaderView::section {{
        background-color: {p['surface_2']};
        color: {p['muted']};
        padding: 9px 10px;
        border: none;
        border-right: 1px solid {p['border']};
        border-bottom: 1px solid {p['border_strong']};
        font-weight: 700;
        font-size: 12px;
    }}
    QHeaderView::section:hover {{ color: {p['accent']}; }}
    QTableView QTableCornerButton::section {{ background: {p['surface_2']}; border: none; }}

    QTableWidget {{
        background-color: {p['surface']};
        border: 1px solid {p['border']};
        border-radius: {RADIUS_CTRL}px;
        gridline-color: {p['grid']};
    }}

    /* ---- Menú ---- */
    QMenuBar {{ background-color: {p['surface']}; border-bottom: 1px solid {p['border']}; }}
    QMenuBar::item {{ padding: 8px 12px; background: transparent; border-radius: 6px; }}
    QMenuBar::item:selected {{ background: {p['surface_2']}; color: {p['accent']}; }}
    QMenu {{ background-color: {p['surface']}; border: 1px solid {p['border_strong']}; border-radius: 10px; padding: 6px; }}
    QMenu::item {{ padding: 8px 24px; border-radius: 6px; }}
    QMenu::item:selected {{ background: {p['accent_soft']}; color: {p['accent']}; }}
    QMenu::separator {{ height: 1px; background: {p['border']}; margin: 6px 8px; }}

    /* ---- Barra de progreso ---- */
    QProgressBar {{
        background-color: {p['surface_2']};
        border: none; border-radius: 4px;
        height: 6px; text-align: center; color: transparent;
    }}
    QProgressBar::chunk {{ background-color: {p['accent']}; border-radius: 4px; }}

    /* ---- Scrollbars ---- */
    QScrollBar:vertical {{ background: transparent; width: 12px; margin: 2px; }}
    QScrollBar::handle:vertical {{ background: {p['border_strong']}; border-radius: 5px; min-height: 30px; }}
    QScrollBar::handle:vertical:hover {{ background: {p['muted']}; }}
    QScrollBar:horizontal {{ background: transparent; height: 12px; margin: 2px; }}
    QScrollBar::handle:horizontal {{ background: {p['border_strong']}; border-radius: 5px; min-width: 30px; }}
    QScrollBar::handle:horizontal:hover {{ background: {p['muted']}; }}
    QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
    QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

    QSplitter::handle {{ background: transparent; }}
    QSplitter::handle:horizontal {{ width: 12px; }}
    """
