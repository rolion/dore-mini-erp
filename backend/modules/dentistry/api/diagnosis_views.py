from django.db import transaction
from rest_framework import serializers
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from config.permissions import CompanyClinicalPermission
from modules.dentistry.application.diagnoses import DiagnosisInput, DiagnosisService
from modules.dentistry.domain.diagnoses import MAX_DIAGNOSIS, DiagnosisValidationError
from modules.dentistry.domain.odontogram_catalog import BY_CODE
from modules.dentistry.infrastructure.adapters import ServiceLookup, SpecialtyLookup
from modules.dentistry.infrastructure.diagnosis_csv import read_rows
from modules.dentistry.infrastructure.diagnosis_repository import DjangoDiagnosisRepository
from shared.tenancy import company_id_from

from .proforma_views import REQUIRED_MODULES, ProformaPagination


class DiagnosisSerializer(serializers.Serializer):
    piece = serializers.IntegerField()
    condition = serializers.CharField(max_length=20)
    surfaces = serializers.ListField(child=serializers.CharField(max_length=1), required=False, default=list,
                                     max_length=7)
    diagnosis = serializers.CharField(max_length=MAX_DIAGNOSIS * 2)
    service_id = serializers.UUIDField(required=False, allow_null=True, default=None)

    def to_input(self) -> DiagnosisInput:
        data = self.validated_data
        return DiagnosisInput(data['piece'], data['condition'], tuple(data['surfaces']), data['diagnosis'],
                              data['service_id'])


def _service(request) -> DiagnosisService:
    company_id = company_id_from(request)
    return DiagnosisService(DjangoDiagnosisRepository(company_id), ServiceLookup(company_id), user_id=request.user.pk,
                            specialties=SpecialtyLookup(company_id, request.user.pk))


def _run(callback):
    try:
        with transaction.atomic():
            return callback()
    except DiagnosisValidationError as exc:
        raise ValidationError(exc.errors) from exc


class DiagnosisView(APIView):
    """Catálogo de diagnósticos (acceso clínico, como el resto de Odontología)."""
    required_modules = REQUIRED_MODULES
    permission_classes = [CompanyClinicalPermission]


class DiagnosisListView(DiagnosisView):
    def get(self, request):
        params = request.query_params
        piece = params.get('piece', '').strip()
        if piece and not piece.isdigit():
            raise ValidationError({'piece': ['Pieza inválida.']})
        condition = params.get('condition', '').strip()
        if condition and condition not in BY_CODE:
            raise ValidationError({'condition': ['Condición inválida.']})
        service = _service(request)
        rows = service.repository.search(piece=int(piece) if piece else None, condition=condition,
                                         query=params.get('q', '').strip()[:100])
        paginator = ProformaPagination()
        page = paginator.paginate_queryset(rows, request, view=self)
        return paginator.get_paginated_response(service.rows(page))

    def post(self, request):
        serializer = DiagnosisSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        service = _service(request)
        return Response(_run(lambda: service.create(serializer.to_input())), status=201)


class DiagnosisDetailView(DiagnosisView):
    def put(self, request, diagnosis_id):
        serializer = DiagnosisSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        service = _service(request)
        result = _run(lambda: service.update(diagnosis_id, serializer.to_input()))
        if result is None:
            raise NotFound('Diagnóstico no encontrado.')
        return Response(result)

    def delete(self, request, diagnosis_id):
        if not _service(request).delete(diagnosis_id):
            raise NotFound('Diagnóstico no encontrado.')
        return Response(status=204)


class DiagnosisImportView(DiagnosisView):
    parser_classes = [MultiPartParser]

    def post(self, request):
        upload = request.FILES.get('file')
        if upload is None:
            raise ValidationError({'file': ['Adjunta un archivo .csv.']})
        service = _service(request)

        def work():
            return service.import_rows(read_rows(upload.name, upload.read(1024 * 1024 + 1)))
        return Response(_run(work))
