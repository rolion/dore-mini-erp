"""API de documentos clínicos (PB-ODO-005; ADR almacenamiento-privado-y-descarga)."""
from urllib.parse import quote

from django.db import transaction
from django.http import FileResponse
from django.utils import timezone
from rest_framework import serializers, status as http
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from config.permissions import CompanyClinicalPermission
from modules.dentistry.application.clinical_documents import (
    ClinicalDocumentService, NewDocumentInput, ReplaceInput, UploadedFile,
)
from modules.dentistry.domain.clinical_documents import (
    DOC_TYPES, LINK_TYPES, MAX_BYTES, MAX_DESCRIPTION, MAX_TITLE, ClinicalDocumentFileMissing,
    ClinicalDocumentNotFound, ClinicalDocumentValidationError, ClinicalDocumentVersionConflict,
)
from modules.dentistry.domain.patient import PatientArchived, PatientNotFound
from modules.dentistry.infrastructure.clinical_document_repository import DjangoClinicalDocumentRepository
from modules.dentistry.infrastructure.file_store import FileSystemFileStore
from modules.dentistry.infrastructure.repository import DjangoPatientRepository
from shared.tenancy import company_id_from

from .proforma_views import REQUIRED_MODULES, Conflict, ProformaPagination, _user_name

# La vista previa en línea queda aislada: sin scripts, sin recursos externos y sin adivinar el tipo.
DOWNLOAD_CSP = "sandbox; default-src 'none'; img-src 'self'; style-src 'unsafe-inline'"


class _MetadataSerializer(serializers.Serializer):
    # Solo forma y tipos; las reglas (vacío, fecha futura) las decide el dominio.
    title = serializers.CharField(max_length=MAX_TITLE * 2, allow_blank=True, trim_whitespace=False)
    study_date = serializers.DateField(required=False, allow_null=True, default=None)
    description = serializers.CharField(required=False, allow_blank=True, default='', max_length=MAX_DESCRIPTION * 2,
                                        trim_whitespace=False)


class NewDocumentSerializer(_MetadataSerializer):
    doc_type = serializers.ChoiceField(choices=DOC_TYPES)
    link_type = serializers.ChoiceField(choices=LINK_TYPES, required=False, allow_blank=True, default='')
    link_id = serializers.UUIDField(required=False, allow_null=True, default=None)

    def to_input(self) -> NewDocumentInput:
        d = self.validated_data
        return NewDocumentInput(d['doc_type'], d['title'], d['study_date'], d['description'], d['link_type'],
                                d['link_id'])


class ReplaceSerializer(_MetadataSerializer):
    expected_version = serializers.IntegerField(min_value=1)

    def to_input(self) -> ReplaceInput:
        d = self.validated_data
        return ReplaceInput(d['title'], d['study_date'], d['expected_version'], d['description'])


class ListFiltersSerializer(serializers.Serializer):
    type = serializers.ChoiceField(choices=DOC_TYPES, required=False)
    study_from = serializers.DateField(required=False)
    study_to = serializers.DateField(required=False)
    link_type = serializers.ChoiceField(choices=(*LINK_TYPES, 'none'), required=False)
    link_id = serializers.UUIDField(required=False)


def _service(request) -> ClinicalDocumentService:
    company_id = company_id_from(request)
    return ClinicalDocumentService(DjangoClinicalDocumentRepository(company_id), FileSystemFileStore(),
                                   DjangoPatientRepository(company_id), user_id=request.user.pk,
                                   user_name=_user_name(request.user), today=timezone.localdate())


def _run(callback, *, atomic=True):
    try:
        if atomic:
            with transaction.atomic():
                return callback()
        return callback()
    except (PatientNotFound, ClinicalDocumentNotFound) as exc:
        raise NotFound(str(exc) or 'No encontrado.') from exc
    except ClinicalDocumentFileMissing as exc:
        raise NotFound({'detail': str(exc), 'code': 'file_missing'}) from exc
    except ClinicalDocumentValidationError as exc:
        raise ValidationError(exc.errors) from exc
    except ClinicalDocumentVersionConflict as exc:
        raise Conflict({'detail': str(exc), 'code': 'version_conflict', 'current_version': exc.current}) from exc
    except PatientArchived as exc:  # AC-12: 400 con el campo `patient`
        raise ValidationError({'patient': [str(exc)]}) from exc


def _read_upload(request) -> UploadedFile | None:
    upload = request.FILES.get('file')
    if upload is None:
        return None
    # Lee como mucho el límite + 1 byte: basta para saber si se excede sin cargar archivos enormes (AC-03).
    return UploadedFile(upload.name or '', upload.read(MAX_BYTES + 1))


def _validated(serializer_class, data):
    serializer = serializer_class(data=data)
    serializer.is_valid(raise_exception=True)
    return serializer


class DocumentView(APIView):
    required_modules = REQUIRED_MODULES
    permission_classes = [CompanyClinicalPermission]


class DocumentPolicyView(DocumentView):
    def get(self, request):
        return Response(ClinicalDocumentService.policy())


class PatientDocumentListCreateView(DocumentView):
    parser_classes = [MultiPartParser]

    def get(self, request, customer_id):
        filters = _validated(ListFiltersSerializer, request.query_params).validated_data
        service = _service(request)
        _run(lambda: service.require_patient(customer_id), atomic=False)
        rows = service.repository.for_patient(
            customer_id, doc_type=filters.get('type', ''), study_from=filters.get('study_from'),
            study_to=filters.get('study_to'), link_type=filters.get('link_type', ''), link_id=filters.get('link_id'))
        paginator = ProformaPagination()
        page = paginator.paginate_queryset(rows, request, view=self)
        return paginator.get_paginated_response(service.summaries(page))

    def post(self, request, customer_id):
        service = _service(request)
        payload = _validated(NewDocumentSerializer, request.data).to_input()
        upload = _read_upload(request)
        document = _run(lambda: service.upload(customer_id, upload, payload))
        return Response(document, status=http.HTTP_201_CREATED)


class PatientDocumentLinksView(DocumentView):
    def get(self, request, customer_id):
        service = _service(request)
        return Response(_run(lambda: service.link_options(customer_id), atomic=False))


class DocumentDetailView(DocumentView):
    def get(self, request, document_id):
        service = _service(request)
        return Response(_run(lambda: service.detail(document_id), atomic=False))


class DocumentVersionCreateView(DocumentView):
    parser_classes = [MultiPartParser]

    def post(self, request, document_id):
        service = _service(request)
        payload = _validated(ReplaceSerializer, request.data).to_input()
        upload = _read_upload(request)
        return Response(_run(lambda: service.replace(document_id, upload, payload)), status=http.HTTP_201_CREATED)


class DocumentFileView(DocumentView):
    def get(self, request, document_id, version_id):
        disposition = request.query_params.get('disposition', 'inline')
        if disposition not in ('inline', 'attachment'):
            raise ValidationError({'disposition': ['Usa inline o attachment.']})
        service = _service(request)
        version, handle = _run(lambda: service.open_file(document_id, version_id), atomic=False)
        response = FileResponse(handle, content_type=version.content_type)
        ascii_name = version.original_filename.encode('ascii', 'ignore').decode().replace('"', '') or 'archivo'
        response['Content-Disposition'] = (
            f'{disposition}; filename="{ascii_name}"; filename*=UTF-8\'\'{quote(version.original_filename)}')
        response['Content-Length'] = str(version.size_bytes)
        response['X-Content-Type-Options'] = 'nosniff'
        response['Content-Security-Policy'] = DOWNLOAD_CSP
        response['Cache-Control'] = 'private, no-store'
        return response
