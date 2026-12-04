from django.utils import timezone

from modules.dentistry.domain.clinical_documents import ClinicalDocumentNotFound
from modules.dentistry.domain.encounter import CANCELLED as ENCOUNTER_CANCELLED
from modules.dentistry.domain.odontogram import CONFIRMED as EVALUATION_CONFIRMED, DRAFT as EVALUATION_DRAFT
from modules.dentistry.domain.treatment_plan import CONFIRMED as PLAN_CONFIRMED, DRAFT as PLAN_DRAFT

from .clinical_document_models import ClinicalDocumentModel, ClinicalDocumentVersionModel
from .encounter_models import EncounterModel
from .evaluation_models import EvaluationModel
from .treatment_plan_models import TreatmentPlanModel


def _local_date(moment):
    return timezone.localtime(moment).date() if moment else None


class DjangoClinicalDocumentRepository:
    """Documentos clínicos de una empresa; toda consulta filtra por `company_id` (INV-07)."""

    def __init__(self, company_id):
        self.company_id = company_id

    def rows(self):
        return ClinicalDocumentModel.objects.filter(company_id=self.company_id)

    def for_patient(self, customer_id, *, doc_type='', study_from=None, study_to=None, link_type='', link_id=None):
        rows = self.rows().filter(customer_id=customer_id)
        if doc_type:
            rows = rows.filter(doc_type=doc_type)
        if study_from:
            rows = rows.filter(current_study_date__gte=study_from)
        if study_to:
            rows = rows.filter(current_study_date__lte=study_to)
        if link_type == 'none':
            rows = rows.filter(link_type='')
        elif link_type:
            rows = rows.filter(link_type=link_type)
            if link_id:
                rows = rows.filter(link_id=link_id)
        return rows

    def get(self, document_id, *, locked=False):
        rows = self.rows().select_for_update() if locked else self.rows()
        row = rows.filter(id=document_id).first()
        if row is None:
            raise ClinicalDocumentNotFound('Documento no encontrado.')
        return row

    def versions(self, document_ids) -> dict:
        """Versiones por documento (desc), en una consulta."""
        result: dict = {}
        for version in ClinicalDocumentVersionModel.objects.filter(
                company_id=self.company_id, document_id__in=list(document_ids)).order_by('document_id', '-version'):
            result.setdefault(version.document_id, []).append(version)
        return result

    def get_version(self, document_id, version_id):
        version = ClinicalDocumentVersionModel.objects.filter(
            company_id=self.company_id, document_id=document_id, id=version_id).first()
        if version is None:
            raise ClinicalDocumentNotFound('Versión no encontrada.')
        return version

    def current_version(self, document):
        return ClinicalDocumentVersionModel.objects.get(document=document, version=document.current_version)

    def create(self, *, customer_id, doc_type, link_type, link_id, version_data) -> ClinicalDocumentModel:
        document = ClinicalDocumentModel.objects.create(
            id=version_data['document_id'], company_id=self.company_id, customer_id=customer_id, doc_type=doc_type,
            link_type=link_type or '', link_id=link_id, current_version=1,
            current_study_date=version_data['study_date'])
        self._add_version(document, 1, None, version_data)
        return document

    def add_version(self, document, number, previous, version_data) -> None:
        self._add_version(document, number, previous, version_data)
        document.current_version = number
        document.current_study_date = version_data['study_date']
        document.save(update_fields=['current_version', 'current_study_date', 'updated_at'])

    def _add_version(self, document, number, previous, data):
        fields = {k: v for k, v in data.items() if k not in ('document_id', 'version_id')}
        ClinicalDocumentVersionModel.objects.create(id=data['version_id'], document=document,
                                                    company_id=self.company_id, version=number, replaces=previous,
                                                    **fields)

    # --- Vínculos clínicos (INV-05): mismo paciente y empresa, dentro de Odontología -----------------------------

    def _link_rows(self, link_type, customer_id):
        """Vinculables (API-07): atenciones no canceladas, planes vigentes, evaluaciones borrador/confirmadas."""
        if link_type == 'encounter':
            return EncounterModel.objects.filter(company_id=self.company_id, customer_id=customer_id).exclude(
                status=ENCOUNTER_CANCELLED)
        if link_type == 'treatment_plan':
            return TreatmentPlanModel.objects.filter(company_id=self.company_id, customer_id=customer_id,
                                                     status__in=(PLAN_DRAFT, PLAN_CONFIRMED))
        return EvaluationModel.objects.filter(company_id=self.company_id, customer_id=customer_id,
                                              status__in=(EVALUATION_DRAFT, EVALUATION_CONFIRMED))

    def link_exists(self, link_type, link_id, customer_id) -> bool:
        return self._link_rows(link_type, customer_id).filter(id=link_id).exists()

    @staticmethod
    def _option(link_type, row) -> dict:
        if link_type == 'encounter':
            return {'type': link_type, 'id': str(row.id), 'label': '', 'date': _local_date(row.started_at)}
        if link_type == 'treatment_plan':
            return {'type': link_type, 'id': str(row.id), 'label': f'{row.number} v{row.version}', 'date': row.date}
        return {'type': link_type, 'id': str(row.id), 'label': f'#{row.sequence}', 'date': row.clinical_date}

    def link_options(self, customer_id) -> list[dict]:
        options = []
        for link_type in ('encounter', 'treatment_plan', 'evaluation'):
            options += [self._option(link_type, row) for row in self._link_rows(link_type, customer_id)]
        return options

    def link_labels(self, refs) -> dict:
        """{(tipo, id): opción} para los vínculos de una página de documentos, una consulta por tipo."""
        labels = {}
        by_type: dict = {}
        for link_type, link_id in refs:
            if link_type:
                by_type.setdefault(link_type, set()).add(link_id)
        for link_type, ids in by_type.items():
            model = {'encounter': EncounterModel, 'treatment_plan': TreatmentPlanModel}.get(link_type, EvaluationModel)
            for row in model.objects.filter(company_id=self.company_id, id__in=ids):
                labels[(link_type, row.id)] = self._option(link_type, row)
        return labels
