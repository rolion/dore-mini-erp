from uuid import UUID

from django.db.models import Prefetch, QuerySet

from modules.dentistry.domain.clinical_session import (
    CONFIRMED, DRAFT, Amendment, ClinicalSession, Intervention,
)
from .clinical_session_models import ClinicalSessionModel, InterventionAmendmentModel
from .treatment_plan_models import TreatmentSessionModel


def _intervention(row: TreatmentSessionModel) -> Intervention:
    return Intervention(row.id, row.item_id, row.lineage_id, row.piece, row.surfaces, row.procedure, row.notes,
                        row.result, row.progress)


def _amendment(row: InterventionAmendmentModel) -> Amendment:
    return Amendment(row.id, row.intervention_id, row.reason, dict(row.before), dict(row.after), row.author_id,
                     row.author_name, row.created_at)


def to_domain(row: ClinicalSessionModel) -> ClinicalSession:
    interventions = sorted(row.interventions.all(), key=lambda r: (r.position, r.created_at))
    amendments = [a for i in interventions for a in i.amendments.all()]
    return ClinicalSession(
        row.id, row.encounter_id, row.appointment_id, row.customer_id, row.status, row.attended_at,
        [_intervention(i) for i in interventions], row.professional_id, row.created_by, row.created_by_name,
        row.created_at, row.confirmed_by, row.confirmed_by_name, row.confirmed_at,
        sorted((_amendment(a) for a in amendments), key=lambda a: (a.created_at, str(a.id))))


class DjangoClinicalSessionRepository:
    """Toda consulta filtra por la empresa recibida."""

    def __init__(self, company_id: UUID):
        self.company_id = company_id

    def _qs(self) -> QuerySet:
        return ClinicalSessionModel.objects.filter(company_id=self.company_id).prefetch_related(
            Prefetch('interventions', queryset=TreatmentSessionModel.objects.prefetch_related('amendments')))

    def for_encounter(self, encounter_id: UUID, *, for_update: bool = False) -> ClinicalSession | None:
        if for_update:
            list(ClinicalSessionModel.objects.select_for_update().filter(
                company_id=self.company_id, encounter_id=encounter_id).values_list('id', flat=True))
        row = self._qs().filter(encounter_id=encounter_id).first()
        return to_domain(row) if row else None

    def get(self, session_id: UUID, *, for_update: bool = False) -> ClinicalSession | None:
        if for_update:
            list(ClinicalSessionModel.objects.select_for_update().filter(
                company_id=self.company_id, pk=session_id).values_list('id', flat=True))
        row = self._qs().filter(pk=session_id).first()
        return to_domain(row) if row else None

    def draft_exists(self, encounter_id: UUID) -> bool:
        return ClinicalSessionModel.objects.filter(company_id=self.company_id, encounter_id=encounter_id,
                                                   status=DRAFT).exists()

    def save_draft(self, session: ClinicalSession, performed_on) -> bool:
        """Crea o reemplaza el borrador y sus intervenciones. Devuelve True si la sesión es nueva."""
        row, created = ClinicalSessionModel.objects.update_or_create(
            company_id=self.company_id, pk=session.id,
            defaults={'encounter_id': session.encounter_id, 'appointment_id': session.appointment_id,
                      'customer_id': session.customer_id, 'status': DRAFT, 'attended_at': session.attended_at,
                      'created_by': session.created_by, 'created_by_name': session.created_by_name})
        TreatmentSessionModel.objects.filter(company_id=self.company_id, session=row).delete()
        TreatmentSessionModel.objects.bulk_create([
            TreatmentSessionModel(
                id=i.id, company_id=self.company_id, session=row, encounter_id=session.encounter_id,
                customer_id=session.customer_id, lineage_id=i.lineage_id, item_id=i.item_id, position=position,
                piece=i.piece, surfaces=i.surfaces, procedure=i.procedure, notes=i.notes, result=i.result,
                progress=i.progress, performed_on=performed_on, created_by=session.created_by or 0,
                created_by_name=session.created_by_name)
            for position, i in enumerate(session.interventions)])
        return created

    def delete_draft(self, session: ClinicalSession) -> None:
        ClinicalSessionModel.objects.filter(company_id=self.company_id, pk=session.id, status=DRAFT).delete()

    def save_confirmation(self, session: ClinicalSession, performed_on) -> None:
        ClinicalSessionModel.objects.filter(company_id=self.company_id, pk=session.id).update(
            status=CONFIRMED, professional_id=session.professional_id, confirmed_by=session.confirmed_by,
            confirmed_by_name=session.confirmed_by_name, confirmed_at=session.confirmed_at)
        TreatmentSessionModel.objects.filter(company_id=self.company_id, session_id=session.id).update(
            performed_on=performed_on)

    def add_amendment(self, amendment: Amendment) -> None:
        InterventionAmendmentModel.objects.create(
            id=amendment.id, company_id=self.company_id, intervention_id=amendment.intervention_id,
            reason=amendment.reason, before=amendment.before, after=amendment.after, author_id=amendment.author_id,
            author_name=amendment.author_name, created_at=amendment.created_at)

    def confirmed_for_patient(self, customer_id: UUID) -> QuerySet:
        return self._qs().filter(customer_id=customer_id, status=CONFIRMED).order_by('-attended_at', '-id')

    @staticmethod
    def entity(row: ClinicalSessionModel) -> ClinicalSession:
        return to_domain(row)
