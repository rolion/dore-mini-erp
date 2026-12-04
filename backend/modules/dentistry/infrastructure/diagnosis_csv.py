"""Lectura del CSV de diagnósticos con la librería estándar: límites de tamaño y filas, columnas por encabezado."""
import csv
import io

from modules.dentistry.domain.diagnoses import CSV_COLUMNS, DiagnosisValidationError

MAX_BYTES = 1024 * 1024
MAX_ROWS = 5000


def _fail(message: str) -> DiagnosisValidationError:
    return DiagnosisValidationError({'file': [message]})


def read_rows(filename: str, content: bytes) -> list[dict]:
    if not (filename or '').lower().endswith('.csv'):
        raise _fail('Formato no admitido: sube un archivo .csv.')
    if not content:
        raise _fail('El archivo está vacío.')
    if len(content) > MAX_BYTES:
        raise _fail('El archivo supera el máximo de 1 MB.')
    try:
        text = content.decode('utf-8-sig')
    except UnicodeDecodeError:
        # Excel en Windows guarda «CSV» en Windows-1252; cualquier byte que no lo sea se rechaza.
        try:
            text = content.decode('cp1252')
        except UnicodeDecodeError as exc:
            raise _fail('El archivo debe estar en UTF-8 o Windows-1252.') from exc
    sample = text[:2048]
    delimiter = ';' if sample.count(';') > sample.count(',') else ','
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    headers = [h.strip() for h in (reader.fieldnames or [])]
    missing = [column for column in CSV_COLUMNS if column not in headers]
    if missing:
        raise _fail(f'Faltan columnas: {", ".join(missing)}.')
    rows = []
    for raw in reader:
        if len(rows) >= MAX_ROWS:
            raise _fail(f'El archivo supera el máximo de {MAX_ROWS} filas.')
        rows.append({(k or '').strip(): (v or '').strip() if isinstance(v, str) else '' for k, v in raw.items()})
    if not rows:
        raise _fail('El archivo no tiene filas.')
    return rows
