from uuid import UUID

from django.db import transaction
from django.db.models import OuterRef, Subquery

from modules.dentistry.domain.treatment_plan import DRAFT, TreatmentItem, TreatmentPlan
from modules.dentistry.domain.service_defaults import FindingRef, clean_surfaces
from modules.dentistry.infrastructure.evaluation_models import EvaluationFindingModel, EvaluationModel
from modules.dentistry.infrastructure.treatment_plan_models import (
    TreatmentItemClosureModel, TreatmentPlanCounterModel, TreatmentPlanItemModel, TreatmentPlanModel,
    TreatmentSessionModel,
)


def to_domain(row: TreatmentPlanModel) -> TreatmentPlan:
    items = [TreatmentItem(i.id, i.lineage_id, i.service_id, i.description, i.unit_price, i.quantity, i.piece,
                           i.surfaces, i.phase, i.planned_sessions, i.observations, i.proforma_line_lineage_id,
                           i.finding_id, i.finding_key, i.source, i.adjusted)
             for i in row.items.all()]
    return TreatmentPlan(row.id, row.number, row.version, row.status, row.customer_id, row.patient_name, row.date,
                         row.professional_id, row.evaluation_id, row.notes, items, row.proforma_number,
                         row.cancellation_reason, row.created_by, tuple(row.dismissed_finding_keys or ()))


class DjangoTreatmentPlanRepository:
    """Toda consulta filtra por la empresa recibida."""

    def __init__(self, company_id: UUID):
        self.company_id = company_id

    def _qs(self):
        return TreatmentPlanModel.objects.filter(company_id=self.company_id).prefetch_related('items')

    def get(self, plan_id: UUID, *, for_update: bool = False) -> TreatmentPlan | None:
        if for_update and not TreatmentPlanModel.objects.select_for_update().filter(
                company_id=self.company_id, pk=plan_id).exists():
            return None
        row = self._qs().filter(pk=plan_id).first()
        return to_domain(row) if row else None

    def lock_number(self, number: str) -> None:
        """Bloquea todas las versiones de un número (serializa revisiones y confirmaciones)."""
        list(TreatmentPlanModel.objects.select_for_update().filter(
            company_id=self.company_id, number=number).values_list('id', flat=True))

    def versions(self, number: str) -> list[TreatmentPlan]:
        return [to_domain(r) for r in self._qs().filter(number=number).order_by('version')]

    def latest_rows(self):
        """Una fila por número: su versión más reciente."""
        newest = TreatmentPlanModel.objects.filter(company_id=self.company_id, number=OuterRef('number')).order_by(
            '-version').values('version')[:1]
        return self._qs().filter(version=Subquery(newest))

    def draft_exists(self, number: str) -> bool:
        return TreatmentPlanModel.objects.filter(company_id=self.company_id, number=number, status=DRAFT).exists()

    def confirmed_for_patient(self, customer_id: UUID) -> list[TreatmentPlan]:
        return [to_domain(r) for r in self._qs().filter(customer_id=customer_id, status='confirmed')]

    def item_plan(self, item_id: UUID) -> tuple[TreatmentPlan, TreatmentItem] | None:
        item = TreatmentPlanItemModel.objects.filter(pk=item_id, plan__company_id=self.company_id).first()
        if item is None:
            return None
        plan = self.get(item.plan_id)
        return plan, next(i for i in plan.items if i.id == item_id)

    def confirmed_item_by_lineage(self, number: str, lineage_id: UUID) -> tuple[TreatmentPlan, TreatmentItem] | None:
        """Ítem del linaje en la versión confirmada vigente de un número de plan (si la hay)."""
        row = self._qs().filter(number=number, status='confirmed').first()
        if row is None:
            return None
        plan = to_domain(row)
        item = next((i for i in plan.items if i.lineage_id == lineage_id), None)
        return (plan, item) if item else None

    def next_number(self) -> str:
        """Consecutivo por empresa; el bloqueo de la fila del contador serializa creaciones concurrentes."""
        TreatmentPlanCounterModel.objects.get_or_create(company_id=self.company_id)
        counter = TreatmentPlanCounterModel.objects.select_for_update().get(company_id=self.company_id)
        counter.last_number += 1
        counter.save(update_fields=['last_number'])
        return f'PT-{counter.last_number:06d}'

    def save(self, plan: TreatmentPlan) -> None:
        with transaction.atomic():
            TreatmentPlanModel.objects.update_or_create(
                id=plan.id, company_id=self.company_id,
                defaults={'number': plan.number, 'version': plan.version, 'status': plan.status,
                          'customer_id': plan.customer_id, 'patient_name': plan.patient_name, 'date': plan.date,
                          'professional_id': plan.professional_id, 'evaluation_id': plan.evaluation_id,
                          'notes': plan.notes, 'proforma_number': plan.proforma_number,
                          'cancellation_reason': plan.cancellation_reason, 'created_by': plan.created_by,
                          'dismissed_finding_keys': list(plan.dismissed_finding_keys)})
            if plan.status == DRAFT:  # solo un borrador pierde ítems
                TreatmentPlanItemModel.objects.filter(plan_id=plan.id).exclude(
                    pk__in=[i.id for i in plan.items]).delete()
            for position, item in enumerate(plan.items):
                TreatmentPlanItemModel.objects.update_or_create(
                    id=item.id, plan_id=plan.id,
                    defaults={'position': position, 'lineage_id': item.lineage_id, 'service_id': item.service_id,
                              'description': item.description, 'unit_price': item.unit_price,
                              'quantity': item.quantity, 'piece': item.piece, 'surfaces': item.surfaces,
                              'phase': item.phase, 'planned_sessions': item.planned_sessions,
                              'observations': item.observations,
                              'proforma_line_lineage_id': item.proforma_line_lineage_id,
                              'finding_id': item.finding_id, 'finding_key': item.finding_key,
                              'source': item.source, 'adjusted': item.adjusted})

    # --- evaluación de referencia -------------------------------------------------------------------------
    def evaluation_usable(self, customer_id: UUID, evaluation_id: UUID) -> bool:
        return EvaluationModel.objects.filter(company_id=self.company_id, customer_id=customer_id,
                                              pk=evaluation_id, status='confirmed').exists()

    def findings_of(self, evaluation_id: UUID) -> list[FindingRef]:
        rows = EvaluationFindingModel.objects.filter(
            evaluation_id=evaluation_id, evaluation__company_id=self.company_id).order_by('position')
        return [FindingRef(r.id, r.piece, r.condition, clean_surfaces(r.surfaces), r.diagnosis) for r in rows]

    def findings_by_ids(self, ids) -> dict[UUID, FindingRef]:
        rows = EvaluationFindingModel.objects.filter(pk__in=list(ids), evaluation__company_id=self.company_id)
        return {r.id: FindingRef(r.id, r.piece, r.condition, clean_surfaces(r.surfaces), r.diagnosis) for r in rows}

    def evaluation_head(self, reference_id: UUID) -> tuple[UUID, int] | None:
        """Última evaluación confirmada de la cadena de enmiendas que empieza en la de referencia."""
        current = EvaluationModel.objects.filter(company_id=self.company_id, pk=reference_id).first()
        while current is not None:
            newer = EvaluationModel.objects.filter(company_id=self.company_id, amends_id=current.pk,
                                                   status='confirmed').first()
            if newer is None:
                return current.pk, current.sequence
            current = newer
        return None

    def evaluation_in_chain(self, reference_id: UUID, candidate_id: UUID) -> bool:
        """La candidata es la de referencia o una enmienda posterior suya."""
        seen = set()
        current = EvaluationModel.objects.filter(company_id=self.company_id, pk=candidate_id).first()
        while current is not None and current.pk not in seen:
            if current.pk == reference_id:
                return True
            seen.add(current.pk)
            current = (EvaluationModel.objects.filter(company_id=self.company_id, pk=current.amends_id).first()
                       if current.amends_id else None)
        return False

    def evaluation_sequence(self, evaluation_id: UUID) -> int | None:
        return EvaluationModel.objects.filter(company_id=self.company_id, pk=evaluation_id).values_list(
            'sequence', flat=True).first()

    # --- intervenciones y cierres (por linaje) -------------------------------------------------------------
    def sessions(self, lineage_ids):
        """Intervenciones de sesiones clínicas confirmadas (los borradores no cuentan como avance)."""
        return list(TreatmentSessionModel.objects.filter(
            company_id=self.company_id, lineage_id__in=list(lineage_ids), session__status='confirmed',
        ).select_related('encounter', 'session').order_by('session__attended_at', 'created_at', 'id'))

    def draft_lineages(self, encounter_id: UUID) -> set[UUID]:
        return set(TreatmentSessionModel.objects.filter(
            company_id=self.company_id, encounter_id=encounter_id, session__status='draft',
        ).values_list('lineage_id', flat=True))

    def items_by_lineage(self, lineage_ids) -> dict[UUID, TreatmentPlanItemModel]:
        """Ítem más reciente de cada linaje (con su plan), para describir intervenciones."""
        rows = TreatmentPlanItemModel.objects.filter(
            plan__company_id=self.company_id, lineage_id__in=list(lineage_ids)).select_related('plan').order_by(
            'lineage_id', 'plan__version')
        return {row.lineage_id: row for row in rows}

    def closures(self, lineage_ids) -> dict[UUID, TreatmentItemClosureModel]:
        rows = TreatmentItemClosureModel.objects.filter(company_id=self.company_id, lineage_id__in=list(lineage_ids))
        return {row.lineage_id: row for row in rows}

    def add_closure(self, **fields) -> TreatmentItemClosureModel:
        return TreatmentItemClosureModel.objects.create(company_id=self.company_id, **fields)
