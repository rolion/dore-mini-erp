"""Catálogo de diagnósticos por pieza, condición y superficies, con servicio opcional (PB-ODO-003, v2). Puro.

La clave de un diagnóstico es `pieza|condición|superficies|texto normalizado`; el hallazgo del odontograma guarda solo
el texto, así que la correspondencia se calcula con esta misma clave (sin vínculo por id).
"""
from dataclasses import dataclass
from uuid import UUID

from modules.dentistry.domain.odontogram_catalog import (
    BY_CODE, CONDITIONS, ON_SURFACES, PERMANENT_TEETH, TEMPORARY_TEETH, WHOLE, valid_surfaces,
)
from modules.dentistry.domain.service_defaults import clean_surfaces

MAX_DIAGNOSIS = 500
VALID_TEETH = frozenset(PERMANENT_TEETH + TEMPORARY_TEETH)
CSV_COLUMNS = ('Pieza', 'Hallazgo', 'Superficie', 'Diagnóstico', 'Servicio posible')
NO_SERVICE = frozenset({'', '—', '-', '–'})
WHOLE_PIECE_TEXTS = frozenset({'toda la pieza', 'no aplica', 'no registrada'})
BY_ABBR = {condition.abbr.upper(): condition.code for condition in CONDITIONS}


class DiagnosisValidationError(Exception):
    def __init__(self, errors: dict):
        self.errors = errors
        super().__init__(errors)


def normalize_text(text) -> str:
    return ' '.join(str(text or '').split())


def diagnosis_key(piece: int, condition: str, surfaces, diagnosis) -> str:
    return f'{piece}|{condition}|{clean_surfaces(surfaces)}|{normalize_text(diagnosis).lower()}'


@dataclass(frozen=True)
class DiagnosisData:
    piece: int
    condition: str
    surfaces: str
    diagnosis: str
    service_id: UUID | None = None

    @property
    def key(self) -> str:
        return diagnosis_key(self.piece, self.condition, self.surfaces, self.diagnosis)


def validate(piece, condition, surfaces, diagnosis, *,
             service_usable: bool | None) -> tuple[DiagnosisData | None, dict]:
    """Normaliza y valida una entrada (INV-10). `service_usable`: None sin servicio; si no, si es activo y propio."""
    errors: dict[str, list[str]] = {}
    if not isinstance(piece, int) or piece not in VALID_TEETH:
        errors['piece'] = ['La pieza no es un número FDI válido.']
    found = BY_CODE.get(condition)
    if found is None:
        errors['condition'] = ['La condición no existe en el odontograma.']
    codes = list(surfaces or [])
    ordered = clean_surfaces(codes)
    if len(ordered) != len(set(codes)) or any(len(str(c)) != 1 for c in codes):
        errors['surfaces'] = ['Superficie inválida.']
    elif 'piece' not in errors and any(c not in valid_surfaces(piece) for c in ordered):
        errors['surfaces'] = ['Alguna superficie no corresponde a la pieza.']
    elif found is not None and found.scope == WHOLE and ordered:
        errors['surfaces'] = ['Esta condición es de pieza completa: no lleva superficies.']
    elif found is not None and found.scope == ON_SURFACES and not ordered:
        errors['surfaces'] = ['Esta condición requiere al menos una superficie.']
    text = normalize_text(diagnosis)
    if not text:
        errors['diagnosis'] = ['El diagnóstico es obligatorio.']
    elif len(text) > MAX_DIAGNOSIS:
        errors['diagnosis'] = [f'Máximo {MAX_DIAGNOSIS} caracteres.']
    if service_usable is False:
        errors['service_id'] = ['El servicio no existe o está inactivo.']
    if errors:
        return None, errors
    return DiagnosisData(piece, condition, ordered, text), {}


# --- importación CSV (INV-14) ---------------------------------------------------------------------------------------
@dataclass(frozen=True)
class CsvRow:
    row: int
    data: DiagnosisData
    service_name: str


def _code(text: str) -> str:
    return text.split('·', 1)[0].strip()


def parse_condition(text) -> str | None:
    return BY_ABBR.get(_code(str(text or '')).upper())


def parse_surfaces(text) -> list[str] | None:
    """`M · Mesial` → [M]; `D + O · Distal y oclusal` → [D, O]; pieza completa → []; texto tras coma ignorado."""
    raw = str(text or '').strip()
    if not raw or raw.lower() in WHOLE_PIECE_TEXTS:
        return []
    codes = [part.strip().upper() for part in _code(raw.split(',', 1)[0]).split('+')]
    return codes if all(len(code) == 1 for code in codes) else None


def parse_rows(rows: list[dict]) -> tuple[list[CsvRow], list[dict]]:
    """Filas válidas y omitidas (`{row, reason}`); `row` cuenta desde 2 (la 1 es el encabezado)."""
    valid: list[CsvRow] = []
    skipped: list[dict] = []
    for index, raw in enumerate(rows, start=2):
        piece_text = str(raw.get('Pieza') or '').strip()
        condition = parse_condition(raw.get('Hallazgo'))
        surfaces = parse_surfaces(raw.get('Superficie'))
        if not piece_text.isdigit():
            skipped.append({'row': index, 'reason': 'Pieza inválida.'})
            continue
        if condition is None:
            name = normalize_text(raw.get('Hallazgo'))
            skipped.append({'row': index, 'reason': f'Hallazgo «{name}» no existe en el odontograma.'})
            continue
        if surfaces is None:
            skipped.append({'row': index, 'reason': f'Superficie «{normalize_text(raw.get("Superficie"))}» inválida.'})
            continue
        found = BY_CODE[condition]
        if found.scope == WHOLE:
            surfaces = []
        data, errors = validate(int(piece_text), condition, surfaces, raw.get('Diagnóstico'), service_usable=None)
        if errors:
            reason = ' '.join(message for messages in errors.values() for message in messages)
            skipped.append({'row': index, 'reason': reason})
            continue
        service = normalize_text(raw.get('Servicio posible'))
        valid.append(CsvRow(index, data, '' if service in NO_SERVICE else service))
    return valid, skipped
