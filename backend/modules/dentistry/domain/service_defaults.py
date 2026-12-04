"""Servicio predeterminado por condición del odontograma y sugerencias del plan (PB-ODO-003, parte 2). Puro.

Reglas aisladas aquí: qué condiciones admiten servicio (provisional, como el catálogo clínico), cómo se validan las
reglas de una clínica, cómo se proponen ítems desde los hallazgos y cómo se calcula la sincronización con una
evaluación enmendada. Nada depende de Django ni de otros módulos.
"""
from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from modules.dentistry.domain.odontogram_catalog import BY_CODE, SURFACE_ORDER

# Condiciones de estado: se registran en el odontograma pero no indican un servicio (provisional).
UNTREATABLE = frozenset({'healthy', 'missing'})
MAX_ALTERNATIVES = 10

# Motivos por los que un hallazgo no genera ítem
NO_DEFAULT, SERVICE_INACTIVE, STATE_ONLY = 'no_default', 'service_inactive', 'state_only'
# Motivos de revisión en la sincronización
FINDING_REMOVED = 'finding_removed'
SOURCE_MANUAL, SOURCE_SUGGESTED = 'manual', 'suggested'
KEEP, REMOVE = 'keep', 'remove'
# Origen del servicio sugerido (UI: «por diagnóstico» / «por condición»)
BASIS_DIAGNOSIS, BASIS_CONDITION = 'diagnosis', 'condition'


class ServiceDefaultsValidationError(Exception):
    def __init__(self, errors: dict):
        self.errors = errors
        super().__init__(errors)


def clean_surfaces(surfaces) -> str:
    """Superficies como texto ordenado y sin repetir (misma forma que usa el plan)."""
    return ''.join(sorted({c for c in (surfaces or '') if c in SURFACE_ORDER}, key=SURFACE_ORDER.__getitem__))


def finding_key(piece: int, condition: str, surfaces) -> str:
    """Clave natural del hallazgo: sobrevive a las enmiendas de la evaluación (que copian filas con id nuevo)."""
    return f'{piece}|{condition}|{clean_surfaces(surfaces)}'


@dataclass(frozen=True)
class FindingRef:
    id: UUID
    piece: int
    condition: str
    surfaces: str = ''
    diagnosis: str = ''

    @property
    def key(self) -> str:
        return finding_key(self.piece, self.condition, self.surfaces)

    @property
    def diagnosis_key(self) -> str:
        """Clave en el catálogo de diagnósticos (misma forma que `domain.diagnoses.diagnosis_key`)."""
        return f'{self.key}|{" ".join(self.diagnosis.split()).lower()}'


@dataclass(frozen=True)
class ServiceRef:
    id: UUID
    name: str
    price: Decimal
    active: bool = True


@dataclass(frozen=True)
class Rule:
    condition: str
    default_service_id: UUID | None = None
    alternative_ids: tuple[UUID, ...] = ()


@dataclass(frozen=True)
class Suggestion:
    finding: FindingRef
    service: ServiceRef
    alternatives: tuple[ServiceRef, ...] = ()
    basis: str = BASIS_CONDITION  # de dónde salió el servicio: el diagnóstico del catálogo o la regla de la condición


@dataclass(frozen=True)
class Unplanned:
    finding: FindingRef
    reason: str


def validate_rules(rules: list[Rule], services: dict[UUID, ServiceRef]) -> list[dict]:
    """Errores por regla (lista paralela, `{}` si es válida). `services` solo trae lo que existe en la empresa."""
    errors: list[dict] = []
    seen: set[str] = set()
    for rule in rules:
        problems: dict[str, list[str]] = {}
        if rule.condition not in BY_CODE:
            problems['condition'] = ['La condición no existe en el odontograma.']
        elif rule.condition in UNTREATABLE:
            problems['condition'] = ['Es un estado sin indicación de servicio.']
        elif rule.condition in seen:
            problems['condition'] = ['La condición está repetida.']
        seen.add(rule.condition)
        if len(rule.alternative_ids) > MAX_ALTERNATIVES:
            problems['alternative_service_ids'] = [f'Máximo {MAX_ALTERNATIVES} alternativas.']
        elif len(set(rule.alternative_ids)) != len(rule.alternative_ids) or (
                rule.default_service_id and rule.default_service_id in rule.alternative_ids):
            problems['alternative_service_ids'] = ['Las alternativas no pueden repetirse ni incluir el predeterminado.']
        if rule.default_service_id and not _usable(services.get(rule.default_service_id)):
            problems['default_service_id'] = ['El servicio no existe o está inactivo.']
        if 'alternative_service_ids' not in problems and any(
                not _usable(services.get(service_id)) for service_id in rule.alternative_ids):
            problems['alternative_service_ids'] = ['Alguna alternativa no existe o está inactiva.']
        errors.append(problems)
    return errors


def _usable(service: ServiceRef | None) -> bool:
    return service is not None and service.active


def _rule_alternatives(rule: Rule | None, services: dict[UUID, ServiceRef], exclude: UUID) -> tuple[ServiceRef, ...]:
    if rule is None:
        return ()
    ids = ((rule.default_service_id,) if rule.default_service_id else ()) + rule.alternative_ids
    seen: set[UUID] = set()
    result = []
    for service_id in ids:
        service = services.get(service_id)
        if _usable(service) and service_id != exclude and service_id not in seen:
            seen.add(service_id)
            result.append(service)
    return tuple(result)


def _diagnosis_service(finding, services: dict[UUID, ServiceRef], diagnoses) -> ServiceRef | None:
    """Servicio activo del diagnóstico del catálogo que coincide con el hallazgo, si lo hay."""
    if not getattr(finding, 'diagnosis', '') or not diagnoses:
        return None
    service_id = diagnoses.get(finding.diagnosis_key)
    service = services.get(service_id) if service_id else None
    return service if _usable(service) else None


def resolve(finding, rules: dict[str, Rule], services: dict[UUID, ServiceRef], diagnoses=None):
    """Servicio resuelto del hallazgo (INV-13): `(servicio, alternativas, motivo si no hay)`.

    Primero el servicio del diagnóstico del catálogo (`diagnoses`: clave de diagnóstico → id), si está activo, aun para
    condiciones de estado; si no, la regla de la condición.
    """
    rule = rules.get(finding.condition)
    diagnosis_service = _diagnosis_service(finding, services, diagnoses)
    if diagnosis_service is not None:
        return diagnosis_service, _rule_alternatives(rule, services, diagnosis_service.id), None
    if finding.condition in UNTREATABLE:
        return None, (), STATE_ONLY
    if rule is None or rule.default_service_id is None:
        return None, (), NO_DEFAULT
    service = services.get(rule.default_service_id)
    if not _usable(service):
        return None, (), SERVICE_INACTIVE
    return service, tuple(s for s in (services.get(i) for i in rule.alternative_ids) if _usable(s)), None


def suggest(findings, rules: dict[str, Rule], services: dict[UUID, ServiceRef], diagnoses=None):
    """Un ítem por hallazgo con servicio resuelto activo; el resto se informa como «sin servicio»."""
    suggestions: list[Suggestion] = []
    unplanned: list[Unplanned] = []
    for finding in findings:
        service, alternatives, reason = resolve(finding, rules, services, diagnoses)
        if service is None:
            unplanned.append(Unplanned(finding, reason))
        else:
            from_diagnosis = _diagnosis_service(finding, services, diagnoses) is service
            suggestions.append(Suggestion(finding, service, alternatives,
                                          BASIS_DIAGNOSIS if from_diagnosis else BASIS_CONDITION))
    return suggestions, unplanned


@dataclass(frozen=True)
class SyncPlan:
    add: tuple[Suggestion, ...] = ()
    remove: tuple = ()  # ítems del plan (TreatmentItem)
    review: tuple = ()  # (ítem, motivo)
    unplanned: tuple[Unplanned, ...] = ()

    @property
    def changed(self) -> bool:
        return bool(self.add or self.remove or self.review)


def compute_sync(items, findings, rules: dict[str, Rule], services: dict[UUID, ServiceRef],
                 dismissed, diagnoses=None) -> SyncPlan:
    """Diferencia entre los ítems sugeridos del plan y los hallazgos vigentes (por clave natural).

    Los ítems heredados de una versión anterior nunca se tocan. Un ítem sugerido cuyo hallazgo desapareció se retira
    si no tuvo ajuste manual; si lo tuvo, pasa a revisión.
    """
    findings = list(findings)
    suggestions, unplanned = suggest(findings, rules, services, diagnoses)
    current = {f.key for f in findings}
    present = {i.finding_key for i in items if i.finding_key}
    dismissed = set(dismissed)
    add = tuple(s for s in suggestions if s.finding.key not in present and s.finding.key not in dismissed)
    remove, review = [], []
    for item in items:
        if item.inherited or item.source != SOURCE_SUGGESTED or not item.finding_key or item.finding_key in current:
            continue
        if item.adjusted:
            review.append((item, FINDING_REMOVED))
        else:
            remove.append(item)
    return SyncPlan(add, tuple(remove), tuple(review), tuple(unplanned))
