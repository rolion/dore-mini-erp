"""Documentos clínicos del expediente (PB-ODO-005): política de archivos, metadatos y versiones.

Dominio puro (sin Django). Un documento pertenece a un paciente, tiene tipo y vínculo clínico fijos y una o más
versiones que solo se agregan (INV-03, INV-04); ninguna se edita ni se borra.
"""
import re
from dataclasses import dataclass
from datetime import date

MAX_BYTES = 10 * 1024 * 1024  # INV-02: 10 MB por archivo
MAX_TITLE = 120
MAX_DESCRIPTION = 1000
MAX_FILENAME = 255

DOC_TYPES = ('RADIOGRAPH', 'CLINICAL_PHOTO', 'CONSENT', 'REPORT', 'PRESCRIPTION', 'OTHER')
LINK_TYPES = ('encounter', 'treatment_plan', 'evaluation')


@dataclass(frozen=True)
class FileFormat:
    content_type: str
    extensions: tuple[str, ...]
    signature: bytes


# INV-01: el formato se decide por la firma de bytes y debe coincidir con la extensión.
FORMATS = (
    FileFormat('image/jpeg', ('jpg', 'jpeg'), b'\xff\xd8\xff'),
    FileFormat('image/png', ('png',), b'\x89PNG\r\n\x1a\n'),
    FileFormat('application/pdf', ('pdf',), b'%PDF-'),
)


class ClinicalDocumentValidationError(Exception):
    def __init__(self, errors: dict):
        super().__init__(str(errors))
        self.errors = errors


class ClinicalDocumentNotFound(Exception):
    pass


class ClinicalDocumentFileMissing(Exception):
    pass


class ClinicalDocumentVersionConflict(Exception):
    """El reemplazo partió de una versión que ya no es la vigente (EDGE-05)."""

    def __init__(self, current: int):
        super().__init__('El documento cambió mientras lo reemplazabas. Recarga para ver la versión vigente.')
        self.current = current


def policy() -> dict:
    return {
        'formats': [{'extension': ext, 'content_type': f.content_type, 'preview': True}
                    for f in FORMATS for ext in f.extensions],
        'max_bytes': MAX_BYTES,
    }


_CONTROL = re.compile(r'[\x00-\x1f\x7f]')


def clean_filename(name: str) -> str:
    """Solo el nombre base, sin rutas ni caracteres de control (EDGE-02); nunca se usa como clave de archivo."""
    base = re.split(r'[\\/]', name or '')[-1]
    base = _CONTROL.sub('', base).strip()
    if len(base) > MAX_FILENAME:
        stem, dot, ext = base.rpartition('.')
        base = (stem[:MAX_FILENAME - len(ext) - 1] + dot + ext) if dot and len(ext) < 10 else base[:MAX_FILENAME]
    return base or 'archivo'


def detect_format(filename: str, head: bytes) -> FileFormat:
    """Formato admitido según firma + extensión (INV-01, EDGE-01, EDGE-03)."""
    extension = (filename or '').rsplit('.', 1)[-1].lower() if '.' in (filename or '') else ''
    for file_format in FORMATS:
        if extension in file_format.extensions:
            if head.startswith(file_format.signature):
                return file_format
            raise ClinicalDocumentValidationError(
                {'file': ['El contenido del archivo no corresponde a su extensión.']})
    raise ClinicalDocumentValidationError({'file': ['Formato no admitido. Usa JPG, PNG o PDF.']})


def validate_file(filename: str, size: int, head: bytes) -> FileFormat:
    if size <= 0:
        raise ClinicalDocumentValidationError({'file': ['El archivo está vacío.']})
    if size > MAX_BYTES:
        raise ClinicalDocumentValidationError({'file': ['El archivo supera el máximo de 10 MB.']})
    return detect_format(filename, head)


@dataclass(frozen=True)
class DocumentMetadata:
    title: str
    study_date: date
    description: str = ''


def validate_metadata(title: str, study_date: date | None, description: str, today: date) -> DocumentMetadata:
    """INV-06: título 1-120, fecha del estudio requerida y no futura, descripción ≤ 1000."""
    errors: dict[str, list[str]] = {}
    title = (title or '').strip()
    description = (description or '').strip()
    if not title:
        errors['title'] = ['El título es obligatorio.']
    elif len(title) > MAX_TITLE:
        errors['title'] = [f'Máximo {MAX_TITLE} caracteres.']
    if study_date is None:
        errors['study_date'] = ['La fecha del estudio es obligatoria.']
    elif study_date > today:
        errors['study_date'] = ['La fecha del estudio no puede ser futura.']
    if len(description) > MAX_DESCRIPTION:
        errors['description'] = [f'Máximo {MAX_DESCRIPTION} caracteres.']
    if errors:
        raise ClinicalDocumentValidationError(errors)
    return DocumentMetadata(title, study_date, description)


def validate_classification(doc_type: str, link_type: str | None, link_id) -> None:
    errors: dict[str, list[str]] = {}
    if doc_type not in DOC_TYPES:
        errors['doc_type'] = ['Tipo de documento inválido.']
    if link_type and link_type not in LINK_TYPES:
        errors['link'] = ['Tipo de vínculo inválido.']
    elif bool(link_type) != bool(link_id):
        errors['link'] = ['Indica el tipo y el registro del vínculo.']
    if errors:
        raise ClinicalDocumentValidationError(errors)


def next_version(current: int, expected: int) -> int:
    """INV-04: la versión nueva sigue a la vigente; si se partió de otra, conflicto (EDGE-05)."""
    if expected != current:
        raise ClinicalDocumentVersionConflict(current)
    return current + 1
