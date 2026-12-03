from uuid import UUID

from django.db import IntegrityError, transaction
from django.db.models import Q

from modules.dentistry.domain.diagnoses import DiagnosisData, DiagnosisValidationError, normalize_text
from modules.dentistry.infrastructure.diagnosis_models import DiagnosisModel

DUPLICATE = {'diagnosis': ['Ese diagnóstico ya está registrado para la pieza, condición y superficies.']}


class DjangoDiagnosisRepository:
    """Toda consulta filtra por la empresa recibida."""

    def __init__(self, company_id: UUID):
        self.company_id = company_id

    def _qs(self):
        return DiagnosisModel.objects.filter(company_id=self.company_id)

    def search(self, *, piece: int | None = None, condition: str = '', query: str = ''):
        rows = self._qs()
        if piece is not None:
            rows = rows.filter(piece=piece)
        if condition:
            rows = rows.filter(condition=condition)
        if query:
            rows = rows.filter(Q(diagnosis__icontains=query))
        return rows.order_by('piece', 'condition', 'surfaces', 'diagnosis', 'id')

    def get(self, diagnosis_id: UUID) -> DiagnosisModel | None:
        return self._qs().filter(pk=diagnosis_id).first()

    def for_pieces(self, pieces) -> list[DiagnosisModel]:
        return list(self._qs().filter(piece__in=list(set(pieces))))

    def keys(self) -> set[tuple]:
        return set(self._qs().values_list('piece', 'condition', 'surfaces', 'diagnosis_key'))

    @staticmethod
    def _fields(data: DiagnosisData) -> dict:
        return {'piece': data.piece, 'condition': data.condition, 'surfaces': data.surfaces,
                'diagnosis': data.diagnosis, 'diagnosis_key': normalize_text(data.diagnosis).lower(),
                'service_id': data.service_id}

    def create(self, data: DiagnosisData, user_id: int | None) -> DiagnosisModel:
        try:
            with transaction.atomic():
                return DiagnosisModel.objects.create(company_id=self.company_id, created_by=user_id,
                                                     **self._fields(data))
        except IntegrityError as exc:
            raise DiagnosisValidationError(DUPLICATE) from exc

    def update(self, row: DiagnosisModel, data: DiagnosisData) -> DiagnosisModel:
        for name, value in self._fields(data).items():
            setattr(row, name, value)
        try:
            with transaction.atomic():
                row.save()
        except IntegrityError as exc:
            raise DiagnosisValidationError(DUPLICATE) from exc
        return row

    def delete(self, row: DiagnosisModel) -> None:
        row.delete()

    def bulk_create(self, items: list[DiagnosisData], user_id: int | None) -> None:
        """Crea en bloque; una clave creada a la vez por otra petición se ignora (la restricción única manda)."""
        rows = [DiagnosisModel(company_id=self.company_id, created_by=user_id, **self._fields(d)) for d in items]
        DiagnosisModel.objects.bulk_create(rows, ignore_conflicts=True, batch_size=500)
