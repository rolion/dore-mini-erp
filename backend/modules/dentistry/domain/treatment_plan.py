"""Plan de tratamiento por pieza dental (PB-ODO-003). Puro: sin Django. Dinero siempre en `Decimal`.

Versionado como la proforma: una fila por (número, versión). Cada ítem tiene un `lineage_id` estable entre versiones.
La aceptación comercial y el avance clínico NO se guardan aquí: se derivan de la proforma vinculada y de las sesiones.
"""
from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal
from uuid import UUID, uuid4

from modules.dentistry.domain.odontogram_catalog import PERMANENT_TEETH, TEMPORARY_TEETH, SURFACE_ORDER, valid_surfaces
from modules.dentistry.domain.service_defaults import KEEP, REMOVE, SOURCE_MANUAL, SOURCE_SUGGESTED

DRAFT, CONFIRMED, SUPERSEDED, CANCELLED = 'draft', 'confirmed', 'superseded', 'cancelled'
STATUSES = (DRAFT, CONFIRMED, SUPERSEDED, CANCELLED)

# Avance clínico (derivado)
PLANNED, IN_PROGRESS, COMPLETED, ITEM_CANCELLED = 'planned', 'in_progress', 'completed', 'cancelled'
CLOSURE_COMPLETED, CLOSURE_CANCELLED = 'completed', 'cancelled'

MAX_ITEMS, MAX_PHASE, MAX_SESSIONS = 100, 20, 99
MAX_QUANTITY = Decimal('9999.99')
MAX_NOTES, MAX_OBSERVATIONS, MAX_REASON = 2000, 500, 500
_CENTS = Decimal('0.01')
VALID_PIECES = frozenset(PERMANENT_TEETH + TEMPORARY_TEETH)


class TreatmentPlanValidationError(Exception):
    def __init__(self, errors: dict):
        self.errors = errors
        super().__init__(errors)


class TreatmentPlanNotFound(Exception):
    pass


class TreatmentPlanStateError(Exception):
    """No procede en el estado actual (409); `code` es estable para que el cliente traduzca."""

    def __init__(self, message: str, code: str = 'invalid_state', detail: dict | None = None):
        super().__init__(message)
        self.code, self.detail = code, detail or {}


def clean_reason(reason) -> str:
    value = reason.strip() if isinstance(reason, str) else ''
    if not value:
        raise TreatmentPlanValidationError({'reason': ['El motivo es obligatorio.']})
    if len(value) > MAX_REASON:
        raise TreatmentPlanValidationError({'reason': [f'El motivo admite hasta {MAX_REASON} caracteres.']})
    return value


def normalize_surfaces(piece: int | None, surfaces) -> str:
    """Superficies ordenadas y sin repetir; solo con pieza y válidas para ella. Lanza ValueError si no."""
    codes = list(surfaces or [])
    if not codes:
        return ''
    if piece is None or any(not isinstance(code, str) for code in codes):
        raise ValueError('surfaces without piece')
    allowed = valid_surfaces(piece)
    unique = {code.strip().upper() for code in codes}
    if not unique <= set(allowed):
        raise ValueError('invalid surface')
    return ''.join(sorted(unique, key=SURFACE_ORDER.__getitem__))


def piece_text(piece: int | None, surfaces: str) -> str:
    """Texto de pieza para la línea de proforma (≤ 20 caracteres): `16` o `16-OD`."""
    if piece is None:
        return ''
    return f'{piece}-{surfaces}' if surfaces else str(piece)


def item_errors(item: 'TreatmentItem') -> dict[str, list[str]]:
    errors: dict[str, list[str]] = {}
    if item.piece is not None and item.piece not in VALID_PIECES:
        errors['piece'] = ['La pieza dental no existe en el catálogo.']
    q = item.quantity
    if q is None or not q.is_finite() or q != q.quantize(_CENTS) or q <= 0 or q > MAX_QUANTITY:
        errors['quantity'] = ['Ingresa una cantidad mayor que cero (máximo 9999.99, dos decimales).']
    if not isinstance(item.phase, int) or not 1 <= item.phase <= MAX_PHASE:
        errors['phase'] = [f'La fase va de 1 a {MAX_PHASE}.']
    if not isinstance(item.planned_sessions, int) or not 1 <= item.planned_sessions <= MAX_SESSIONS:
        errors['planned_sessions'] = [f'Las sesiones previstas van de 1 a {MAX_SESSIONS}.']
    if len(item.observations) > MAX_OBSERVATIONS:
        errors['observations'] = [f'Máximo {MAX_OBSERVATIONS} caracteres.']
    return errors


@dataclass(frozen=True)
class TreatmentItem:
    id: UUID
    lineage_id: UUID
    service_id: UUID
    description: str
    unit_price: Decimal  # precio de referencia del catálogo al planificar; el cobrable es el de la proforma
    quantity: Decimal
    piece: int | None = None
    surfaces: str = ''
    phase: int = 1
    planned_sessions: int = 1
    observations: str = ''
    proforma_line_lineage_id: UUID | None = None
    # PB-ODO-003 parte 2: vínculo con el hallazgo de la evaluación de referencia
    finding_id: UUID | None = None
    finding_key: str = ''
    source: str = SOURCE_MANUAL
    adjusted: bool = False

    @property
    def inherited(self) -> bool:
        return self.id != self.lineage_id

    @property
    def piece_label(self) -> str:
        return piece_text(self.piece, self.surfaces)

    def content(self) -> tuple:
        return (self.service_id, self.quantity, self.piece, self.surfaces, self.phase, self.planned_sessions,
                self.observations)

    @classmethod
    def new(cls, **fields) -> 'TreatmentItem':
        item_id = uuid4()
        return cls(item_id, item_id, **fields)


def clinical_status(sessions: int, closure: str | None, plan_status: str) -> str:
    """Avance clínico derivado de las sesiones y del cierre explícito (nunca por contar sesiones)."""
    if closure == CLOSURE_COMPLETED:
        return COMPLETED
    if closure == CLOSURE_CANCELLED or plan_status == CANCELLED:
        return ITEM_CANCELLED
    return IN_PROGRESS if sessions > 0 else PLANNED


@dataclass
class TreatmentPlan:
    id: UUID
    number: str
    version: int
    status: str
    customer_id: UUID
    patient_name: str
    date: date
    professional_id: UUID | None = None
    evaluation_id: UUID | None = None
    notes: str = ''
    items: list[TreatmentItem] = field(default_factory=list)
    proforma_number: str = ''
    cancellation_reason: str = ''
    created_by: int | None = None
    dismissed_finding_keys: tuple[str, ...] = ()

    @classmethod
    def create(cls, *, number: str, customer_id: UUID, patient_name: str, date: date, professional_id: UUID,
               evaluation_id: UUID | None = None, notes: str = '', items=(), created_by: int | None = None):
        plan = cls(uuid4(), number, 1, DRAFT, customer_id, patient_name, date, created_by=created_by)
        plan.replace_content(patient_name=patient_name, date=date, professional_id=professional_id,
                             evaluation_id=evaluation_id, notes=notes, items=items)
        return plan

    def replace_content(self, *, patient_name: str, date: date, professional_id: UUID | None,
                        evaluation_id: UUID | None, notes: str, items) -> None:
        if self.status != DRAFT:
            raise TreatmentPlanStateError('Solo se puede editar un plan en borrador.', 'plan_not_draft')
        items = list(items)
        errors: dict = {}
        if professional_id is None:
            errors['professional_id'] = ['Elige al profesional responsable.']
        if len(notes) > MAX_NOTES:
            errors['notes'] = [f'Máximo {MAX_NOTES} caracteres.']
        if len(items) > MAX_ITEMS:
            errors['items'] = [f'Máximo {MAX_ITEMS} ítems.']
        else:
            per_item = [item_errors(item) for item in items]
            if any(per_item):
                errors['items'] = per_item
        if errors:
            raise TreatmentPlanValidationError(errors)
        suggested_keys = [i.finding_key for i in items if i.source == SOURCE_SUGGESTED and i.finding_key]
        if len(set(suggested_keys)) != len(suggested_keys):
            raise TreatmentPlanValidationError({'items': [
                {'finding_id': ['Ya existe un ítem sugerido para este hallazgo.']} if i.source == SOURCE_SUGGESTED
                and suggested_keys.count(i.finding_key) > 1 else {} for i in items]})
        inherited = {item.id: item for item in self.items if item.inherited}
        kept = {item.id: item for item in items}
        for item_id, original in inherited.items():  # los ítems heredados no se editan ni se quitan
            current = kept.get(item_id)
            if current is None or current.content() != original.content():
                raise TreatmentPlanStateError(
                    'Un ítem heredado de la versión anterior no se puede editar ni quitar.', 'item_inherited')
        self._remember_dismissed(items)
        self.patient_name, self.date, self.professional_id = patient_name, date, professional_id
        self.evaluation_id, self.notes = evaluation_id, notes
        self.items = items

    def _remember_dismissed(self, new_items) -> None:
        """Quitar una sugerencia a mano la descarta: la sincronización no vuelve a proponerla."""
        kept_ids = {i.id for i in new_items}
        present = {i.finding_key for i in new_items if i.finding_key}
        dismissed = set(self.dismissed_finding_keys) - present
        dismissed |= {i.finding_key for i in self.items if i.id not in kept_ids and not i.inherited
                      and i.source == SOURCE_SUGGESTED and i.finding_key}
        self.dismissed_finding_keys = tuple(sorted(dismissed))

    def confirm(self) -> None:
        if self.status != DRAFT:
            raise TreatmentPlanStateError('Solo se puede confirmar un plan en borrador.', 'plan_not_draft')
        errors: dict = {}
        if not self.items:
            errors['items'] = ['Agrega al menos un ítem para confirmar el plan.']
        if self.evaluation_id is None:
            errors['evaluation_id'] = ['Elige la evaluación de referencia para confirmar el plan.']
        if errors:
            raise TreatmentPlanValidationError(errors)
        self.status = CONFIRMED

    def supersede(self) -> None:
        if self.status != CONFIRMED:
            raise TreatmentPlanStateError('Solo un plan confirmado puede ser reemplazado.', 'plan_not_confirmed')
        self.status = SUPERSEDED

    def cancel(self, reason) -> None:
        clean = clean_reason(reason)
        if self.status not in (DRAFT, CONFIRMED):
            raise TreatmentPlanStateError('El plan ya no admite cancelación.', 'plan_not_cancellable')
        self.status, self.cancellation_reason = CANCELLED, clean

    def new_revision(self) -> 'TreatmentPlan':
        """Borrador `version + 1` con los ítems copiados (mismo linaje y vínculo con la proforma)."""
        if self.status != CONFIRMED:
            raise TreatmentPlanStateError('Solo se puede revisar un plan confirmado.', 'plan_not_confirmed')
        copied = [replace(item, id=uuid4()) for item in self.items]
        return TreatmentPlan(uuid4(), self.number, self.version + 1, DRAFT, self.customer_id, self.patient_name,
                             self.date, self.professional_id, self.evaluation_id, self.notes, copied,
                             self.proforma_number, '', self.created_by, self.dismissed_finding_keys)

    def link_items(self, links: dict[UUID, UUID], proforma_number: str) -> None:
        """Vincula ítems (por id) con el linaje de su línea de proforma. Solo en un plan confirmado."""
        if self.status != CONFIRMED:
            raise TreatmentPlanStateError('Solo un plan confirmado genera proforma.', 'plan_not_confirmed')
        self.proforma_number = proforma_number
        self.items = [replace(item, proforma_line_lineage_id=links[item.id]) if item.id in links else item
                      for item in self.items]

    def apply_sync(self, *, evaluation_id: UUID, add, remove_ids, resolutions: dict) -> None:
        """Aplica una sincronización con la evaluación (solo borrador; nunca toca ítems heredados).

        `add`: ítems nuevos; `remove_ids`: ítems sugeridos no ajustados cuyo hallazgo desapareció;
        `resolutions`: `{item_id: keep|remove}` para los ajustados. `keep` los vuelve manuales (ya no se sincronizan).
        """
        if self.status != DRAFT:
            raise TreatmentPlanStateError('Solo se puede sincronizar un plan en borrador.', 'plan_not_draft')
        removing = set(remove_ids) | {i for i, decision in resolutions.items() if decision == REMOVE}
        items = []
        for item in self.items:
            if item.id in removing and not item.inherited:
                continue
            if resolutions.get(item.id) == KEEP and not item.inherited:
                item = replace(item, source=SOURCE_MANUAL)
            items.append(item)
        items.extend(add)
        if len(items) > MAX_ITEMS:
            raise TreatmentPlanValidationError({'items': [f'Máximo {MAX_ITEMS} ítems.']})
        self.items, self.evaluation_id = items, evaluation_id
