import csv
import os
from typing import Dict, List, Tuple, Optional


CSV_DELIMITERS = [";", ",", "\t", "|"]


def sniff_delimiter(sample: str) -> str:
    # Excel en es-MX/es-ES exporta CSV con ';'. No asumir ',': detectar el
    # separador real a partir de una muestra del archivo.
    if not sample:
        return ","
    try:
        return csv.Sniffer().sniff(sample, delimiters="".join(CSV_DELIMITERS)).delimiter
    except Exception:
        first_line = sample.splitlines()[0] if sample.splitlines() else ""
        counts = {d: first_line.count(d) for d in CSV_DELIMITERS}
        best = max(counts, key=counts.get)
        return best if counts[best] > 0 else ","


def read_material_file(path: str):
    ext = os.path.splitext(path)[1].lower()

    if ext == ".csv":
        for enc in ("utf-8-sig", "cp1252", "latin-1"):
            try:
                with open(path, "r", encoding=enc, newline="") as fh:
                    sample = fh.read(8192)
                    fh.seek(0)
                    delimiter = sniff_delimiter(sample)
                    reader = csv.DictReader(fh, delimiter=delimiter)
                    headers = [str(v).strip() for v in (reader.fieldnames or []) if str(v).strip()]
                    rows = []
                    for row in reader:
                        clean = {str(k).strip(): ("" if v is None else str(v)) for k, v in row.items() if k is not None}
                        rows.append(clean)
                if headers:
                    return headers, rows, None
            except Exception:
                continue
        return None, None, "No se pudo leer el CSV o no contiene encabezados validos."

    if ext in (".xlsx", ".xlsm"):
        try:
            from openpyxl import load_workbook
        except ImportError:
            return None, None, "Para cargar Excel instala openpyxl: pip install openpyxl"

        try:
            wb = load_workbook(path, read_only=True, data_only=True)
            ws = wb[wb.sheetnames[0]]
            header_row = next(ws.iter_rows(min_row=1, max_row=1, values_only=True), None)
            headers = [str(v).strip() for v in (header_row or []) if v is not None and str(v).strip()]
            rows = []
            if headers:
                for row_vals in ws.iter_rows(min_row=2, values_only=True):
                    row_dict = {}
                    for i, h in enumerate(headers):
                        val = row_vals[i] if i < len(row_vals) else ""
                        row_dict[h] = "" if val is None else str(val)
                    rows.append(row_dict)
            wb.close()
        except Exception as ex:
            return None, None, f"No se pudo leer el archivo Excel: {ex}"

        if not headers:
            return None, None, "El Excel no contiene encabezados en la primera fila."
        return headers, rows, None

    return None, None, "Formato no soportado. Usa CSV, XLSX o XLSM."
