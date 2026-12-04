"""Sugerencias del plan desde los hallazgos de una evaluación (PB-ODO-003). Puro.

Desde v4 el servicio sugerido sale solo del catálogo de diagnósticos (ADR `diagnostico-unica-fuente`): aquí viven cómo
se resuelve el servicio de un hallazgo, cómo se proponen ítems y cómo se calcula la sincronización con una evaluación
enmendada. Nada depende de Django ni de otros módulos.
"""
from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from modules.dentistry.domain.odontogram_catalog import SURFACE_ORDER

# Condiciones de estado: se registran en el odontograma pero no indican un servicio (provisional).
UNTREATABLE = frozenset({'healthy', 'missing'})

# Motivos por los que un hallazgo no genera ítem
NO_DIAGNOSIS_SERVICE, STATE_ONLY = 'no_diagnosis_service', 'state_only'
# Motivos de revisión en la sincronización
FINDING_REMOVED = 'finding_removed'
SOURCE_MANUAL, SOURCE_SUGGESTED = 'manual', 'suggested'
KEEP, REMOVE = 'keep', 'remove'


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
class Suggestion:
    finding: FindingRef
    service: ServiceRef


@dataclass(frozen=True)
class Unplanned:
    finding: FindingRef
    reason: str


def resolve(finding, services: dict[UUID, ServiceRef], diagnoses=None):
    """Servicio resuelto del hallazgo (INV-13): `(servicio, motivo si no hay)`.

    El servicio activo del diagnóstico del catálogo (`diagnoses`: clave de diagnóstico → id), aun para condiciones de
    estado; si no hay, el hallazgo queda sin servicio.
    """
    service_id = diagnoses.get(finding.diagnosis_key) if diagnoses and getattr(finding, 'diagnosis', '') else None
    service = services.get(service_id) if service_id else None
    if service is not None and service.active:
        return service, None
    return None, STATE_ONLY if finding.condition in UNTREATABLE else NO_DIAGNOSIS_SERVICE


def suggest(findings, services: dict[UUID, ServiceRef], diagnoses=None):
    """Un ítem por hallazgo con servicio resuelto activo; el resto se informa como «sin servicio»."""
    suggestions: list[Suggestion] = []
    unplanned: list[Unplanned] = []
    for finding in findings:
        service, reason = resolve(finding, services, diagnoses)
        if service is None:
            unplanned.append(Unplanned(finding, reason))
        else:
            suggestions.append(Suggestion(finding, service))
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


def compute_sync(items, findings, services: dict[UUID, ServiceRef], dismissed, diagnoses=None) -> SyncPlan:
    """Diferencia entre los ítems sugeridos del plan y los hallazgos vigentes (por clave natural).

    Los ítems heredados de una versión anterior nunca se tocan. Un ítem sugerido cuyo hallazgo desapareció se retira
    si no tuvo ajuste manual; si lo tuvo, pasa a revisión.
    """
    findings = list(findings)
    suggestions, unplanned = suggest(findings, services, diagnoses)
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
