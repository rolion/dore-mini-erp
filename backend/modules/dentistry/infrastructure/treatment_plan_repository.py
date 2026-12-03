from uuid import UUID

from django.db import transaction
from django.db.models import OuterRef, Subquery

from modules.dentistry.domain.treatment_plan import DRAFT, TreatmentItem, TreatmentPlan
from modules.dentistry.infrastructure.evaluation_models import EvaluationModel
from modules.dentistry.infrastructure.treatment_plan_models import (
    TreatmentItemClosureModel, TreatmentPlanCounterModel, TreatmentPlanItemModel, TreatmentPlanModel,
    TreatmentSessionModel,
)


def to_domain(row: TreatmentPlanModel) -> TreatmentPlan:
    items = [TreatmentItem(i.id, i.lineage_id, i.service_id, i.description, i.unit_price, i.quantity, i.piece,
                           i.surfaces, i.phase, i.planned_sessions, i.observations, i.proforma_line_lineage_id)
             for i in row.items.all()]
    return TreatmentPlan(row.id, row.number, row.version, row.status, row.customer_id, row.patient_name, row.date,
                         row.professional_id, row.evaluation_id, row.notes, items, row.proforma_number,
                         row.cancellation_reason, row.created_by)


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
                          'cancellation_reason': plan.cancellation_reason, 'created_by': plan.created_by})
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
                              'proforma_line_lineage_id': item.proforma_line_lineage_id})

    # --- evaluación de referencia -------------------------------------------------------------------------
    def evaluation_usable(self, customer_id: UUID, evaluation_id: UUID) -> bool:
        return EvaluationModel.objects.filter(company_id=self.company_id, customer_id=customer_id,
                                              pk=evaluation_id, status='confirmed').exists()

    # --- sesiones y cierres (por linaje) ------------------------------------------------------------------
    def sessions(self, lineage_ids):
        return list(TreatmentSessionModel.objects.filter(
            company_id=self.company_id, lineage_id__in=list(lineage_ids)).select_related('encounter'))

    def session_of(self, encounter_id: UUID, lineage_id: UUID) -> TreatmentSessionModel | None:
        return TreatmentSessionModel.objects.filter(
            company_id=self.company_id, encounter_id=encounter_id, lineage_id=lineage_id).first()

    def add_session(self, **fields) -> TreatmentSessionModel:
        return TreatmentSessionModel.objects.create(company_id=self.company_id, **fields)

    def closures(self, lineage_ids) -> dict[UUID, TreatmentItemClosureModel]:
        rows = TreatmentItemClosureModel.objects.filter(company_id=self.company_id, lineage_id__in=list(lineage_ids))
        return {row.lineage_id: row for row in rows}

    def add_closure(self, **fields) -> TreatmentItemClosureModel:
        return TreatmentItemClosureModel.objects.create(company_id=self.company_id, **fields)
