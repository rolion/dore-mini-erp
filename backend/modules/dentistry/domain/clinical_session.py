"""Sesión clínica de una atención (PB-ODO-004). Pura: sin Django.

Una sesión por atención, con una intervención por ítem (linaje) del plan. Borrador editable → confirmación inmutable;
después solo se registran enmiendas que conservan el original (INV-01..07 del plan).
"""
from dataclasses import dataclass, field, replace
from datetime import datetime, timedelta
from uuid import UUID, uuid4

from modules.dentistry.domain.treatment_plan import normalize_surfaces

DRAFT, CONFIRMED = 'draft', 'confirmed'
CONTINUES, COMPLETES = 'continues', 'completes'
PROGRESS = (CONTINUES, COMPLETES)
MAX_INTERVENTIONS, MAX_PROCEDURE, MAX_NOTES, MAX_RESULT, MAX_REASON = 50, 150, 2000, 500, 500
AMENDABLE = ('surfaces', 'procedure', 'notes', 'result')
FUTURE_TOLERANCE = timedelta(minutes=5)
PAST_TOLERANCE = timedelta(days=1)


class ClinicalSessionValidationError(Exception):
    def __init__(self, errors: dict):
        self.errors = errors
        super().__init__(errors)


class ClinicalSessionStateError(Exception):
    """No procede en el estado actual (409); `code` estable para que el cliente traduzca."""

    def __init__(self, message: str, code: str = 'invalid_state', detail: dict | None = None):
        super().__init__(message)
        self.code, self.detail = code, detail or {}


class ClinicalSessionNotFound(Exception):
    pass


class NotPractitioner(Exception):
    """El usuario no es un profesional activo con especialidad vinculado a su cuenta (403)."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def write_block_reason(practitioner: dict | None) -> str | None:
    """None si el profesional puede registrar; si no, el motivo estable."""
    if practitioner is None:
        return 'no_practitioner'
    if not practitioner['active']:
        return 'practitioner_inactive'
    if not practitioner['has_specialty']:
        return 'no_specialty'
    return None


def clean_reason(reason) -> str:
    value = reason.strip() if isinstance(reason, str) else ''
    if not value:
        raise ClinicalSessionValidationError({'reason': ['El motivo es obligatorio.']})
    if len(value) > MAX_REASON:
        raise ClinicalSessionValidationError({'reason': [f'El motivo admite hasta {MAX_REASON} caracteres.']})
    return value


def clean_surfaces(piece: int | None, surfaces) -> str:
    try:
        return normalize_surfaces(piece, surfaces)
    except ValueError as exc:
        raise ClinicalSessionValidationError({'surfaces': ['Superficies no válidas para la pieza.']}) from exc


@dataclass(frozen=True)
class Intervention:
    id: UUID
    item_id: UUID | None
    lineage_id: UUID
    piece: int | None = None
    surfaces: str = ''
    procedure: str = ''
    notes: str = ''
    result: str = ''
    progress: str = CONTINUES

    def content(self) -> dict:
        return {'surfaces': self.surfaces, 'procedure': self.procedure, 'notes': self.notes, 'result': self.result}

    def errors(self) -> dict[str, list[str]]:
        errors: dict[str, list[str]] = {}
        if not self.procedure.strip():
            errors['procedure'] = ['Indica el procedimiento realizado.']
        elif len(self.procedure) > MAX_PROCEDURE:
            errors['procedure'] = [f'Máximo {MAX_PROCEDURE} caracteres.']
        if len(self.notes) > MAX_NOTES:
            errors['notes'] = [f'Máximo {MAX_NOTES} caracteres.']
        if len(self.result) > MAX_RESULT:
            errors['result'] = [f'Máximo {MAX_RESULT} caracteres.']
        if self.progress not in PROGRESS:
            errors['progress'] = ['Avance inválido.']
        if self.surfaces and self.piece is None:
            errors['surfaces'] = ['Sin pieza no hay superficies.']
        return errors

    @classmethod
    def new(cls, **fields) -> 'Intervention':
        return cls(uuid4(), **fields)


@dataclass(frozen=True)
class Amendment:
    id: UUID
    intervention_id: UUID
    reason: str
    before: dict
    after: dict
    author_id: int | None
    author_name: str
    created_at: datetime


@dataclass
class ClinicalSession:
    id: UUID
    encounter_id: UUID
    appointment_id: UUID
    customer_id: UUID
    status: str
    attended_at: datetime
    interventions: list[Intervention] = field(default_factory=list)
    professional_id: UUID | None = None
    created_by: int | None = None
    created_by_name: str = ''
    created_at: datetime | None = None
    confirmed_by: int | None = None
    confirmed_by_name: str = ''
    confirmed_at: datetime | None = None
    amendments: list[Amendment] = field(default_factory=list)

    @classmethod
    def new(cls, *, encounter_id: UUID, appointment_id: UUID, customer_id: UUID, attended_at: datetime,
            created_by: int | None, created_by_name: str) -> 'ClinicalSession':
        return cls(uuid4(), encounter_id, appointment_id, customer_id, DRAFT, attended_at,
                   created_by=created_by, created_by_name=created_by_name)

    # --- borrador -------------------------------------------------------------------------------------------
    def replace_draft(self, *, attended_at: datetime, interventions, earliest: datetime, now: datetime) -> None:
        if self.status != DRAFT:
            raise ClinicalSessionStateError('La sesión ya está confirmada; solo admite enmiendas.',
                                            'session_confirmed')
        interventions = list(interventions)
        errors: dict = {}
        if attended_at > now + FUTURE_TOLERANCE:
            errors['attended_at'] = ['La fecha y hora de atención no puede ser futura.']
        elif attended_at < earliest - PAST_TOLERANCE:
            errors['attended_at'] = ['La fecha y hora de atención es anterior a la atención.']
        if len(interventions) > MAX_INTERVENTIONS:
            errors['interventions'] = [f'Máximo {MAX_INTERVENTIONS} intervenciones.']
        else:
            lineages = [i.lineage_id for i in interventions]
            per_item = [i.errors() for i in interventions]
            for index, lineage in enumerate(lineages):
                if lineages.count(lineage) > 1:
                    per_item[index].setdefault('item_id', ['El ítem ya está en la sesión.'])
            if any(per_item):
                errors['interventions'] = per_item
        if errors:
            raise ClinicalSessionValidationError(errors)
        self.attended_at, self.interventions = attended_at, interventions

    # --- confirmación ---------------------------------------------------------------------------------------
    def confirm(self, *, professional_id: UUID, user_id: int | None, user_name: str, now: datetime) -> bool:
        """Fija ejecutor, autor y fecha. Devuelve False si ya estaba confirmada (reintento idempotente)."""
        if self.status == CONFIRMED:
            return False
        if not self.interventions:
            raise ClinicalSessionValidationError({'interventions': ['Agrega al menos una intervención.']})
        self.status, self.professional_id = CONFIRMED, professional_id
        self.confirmed_by, self.confirmed_by_name, self.confirmed_at = user_id, user_name, now
        return True

    def completing(self) -> list[Intervention]:
        return [i for i in self.interventions if i.progress == COMPLETES]

    # --- enmiendas ------------------------------------------------------------------------------------------
    def intervention(self, intervention_id: UUID) -> Intervention:
        found = next((i for i in self.interventions if i.id == intervention_id), None)
        if found is None:
            raise ClinicalSessionNotFound()
        return found

    def current(self, intervention: Intervention) -> dict:
        """Contenido vigente: el de la última enmienda, o el original."""
        latest = [a for a in self.amendments if a.intervention_id == intervention.id]
        return dict(latest[-1].after) if latest else intervention.content()

    def amend(self, intervention_id: UUID, changes: dict, reason, *, author_id: int | None, author_name: str,
              now: datetime) -> Amendment:
        clean = clean_reason(reason)
        if self.status != CONFIRMED:
            raise ClinicalSessionStateError('Solo se enmienda una sesión confirmada.', 'session_not_confirmed')
        intervention = self.intervention(intervention_id)
        before = self.current(intervention)
        after = {**before, **{k: v for k, v in changes.items() if k in AMENDABLE}}
        probe = replace(intervention, **after)
        errors = {k: v for k, v in probe.errors().items() if k in AMENDABLE}
        if errors:
            raise ClinicalSessionValidationError(errors)
        if after == before:
            raise ClinicalSessionValidationError({'changes': ['La enmienda no cambia nada.']})
        amendment = Amendment(uuid4(), intervention.id, clean, before, after, author_id, author_name, now)
        self.amendments.append(amendment)
        return amendment
