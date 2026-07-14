from openpyxl import Workbook


def export_rows_to_excel(path: str, rows, columns=None):
    """Exporta filas a Excel.

    Si `columns` se pasa, se usa ese orden EXACTO de columnas (util para que la
    salida conserve el mismo orden que el archivo de entrada mas las columnas
    extra). Si no, se infiere el orden a partir de las claves de las filas
    (primera aparicion), como comportamiento historico.
    """
    wb = Workbook()
    ws = wb.active
    ws.title = "Resultados"

    rows = list(rows or [])

    if columns is None:
        headers = []
        seen = set()
        for row in rows:
            for k in row.keys():
                if k not in seen:
                    seen.add(k)
                    headers.append(k)
    else:
        headers = list(columns)

    if not rows and not headers:
        wb.save(path)
        return

    ws.append(headers)
    for row in rows:
        ws.append([row.get(h, "") for h in headers])

    wb.save(path)
