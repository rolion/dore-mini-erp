"""API de la sesión clínica de una atención y de la evolución del paciente (PB-ODO-004)."""
from django.db import transaction
from rest_framework import serializers
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from config.permissions import CompanyClinicalPermission
from modules.dentistry.application.clinical_sessions import ClinicalSessionService, InterventionInput, SessionInput
from modules.dentistry.domain.clinical_session import (
    MAX_INTERVENTIONS, MAX_NOTES, MAX_PROCEDURE, MAX_REASON, MAX_RESULT, PROGRESS, ClinicalSessionNotFound,
    ClinicalSessionStateError, ClinicalSessionValidationError, NotPractitioner, write_block_reason,
)
from modules.dentistry.domain.encounter import EncounterNotFound
from modules.dentistry.domain.patient import PatientArchived, PatientNotFound
from modules.dentistry.domain.proforma import DentalProformaValidationError
from modules.dentistry.domain.treatment_plan import TreatmentPlanNotFound
from modules.dentistry.infrastructure.adapters import (
    AgendaAdapter, CustomersAdapter, PatientGate, PractitionerLookup, ProfessionalLookup,
)
from modules.dentistry.infrastructure.clinical_session_repository import DjangoClinicalSessionRepository
from modules.dentistry.infrastructure.encounter_repository import DjangoEncounterRepository
from modules.dentistry.infrastructure.repository import DjangoPatientRepository
from modules.dentistry.infrastructure.treatment_plan_repository import DjangoTreatmentPlanRepository
from shared.tenancy import company_id_from

from .proforma_views import REQUIRED_MODULES, Conflict, _user_name

NOT_PRACTITIONER = 'Solo un profesional activo con especialidad vinculado a tu usuario puede registrar sesiones.'


class InterventionSerializer(serializers.Serializer):
    item_id = serializers.UUIDField()
    surfaces = serializers.ListField(child=serializers.CharField(max_length=2), required=False, default=list,
                                     max_length=7)
    procedure = serializers.CharField(required=False, allow_blank=True, default='', max_length=MAX_PROCEDURE)
    notes = serializers.CharField(required=False, allow_blank=True, default='', max_length=MAX_NOTES)
    result = serializers.CharField(required=False, allow_blank=True, default='', max_length=MAX_RESULT)
    progress = serializers.ChoiceField(choices=PROGRESS, required=False, default='continues')


class SessionSerializer(serializers.Serializer):
    attended_at = serializers.DateTimeField()
    interventions = InterventionSerializer(many=True, max_length=MAX_INTERVENTIONS)

    def to_input(self) -> SessionInput:
        data = self.validated_data
        return SessionInput(data['attended_at'], [
            InterventionInput(i['item_id'], tuple(i['surfaces']), i['procedure'], i['notes'], i['result'],
                              i['progress']) for i in data['interventions']])


class AmendSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, default='', max_length=MAX_REASON)
    surfaces = serializers.ListField(child=serializers.CharField(max_length=2), required=False, max_length=7)
    procedure = serializers.CharField(required=False, allow_blank=True, max_length=MAX_PROCEDURE)
    notes = serializers.CharField(required=False, allow_blank=True, max_length=MAX_NOTES)
    result = serializers.CharField(required=False, allow_blank=True, max_length=MAX_RESULT)


class EvolutionPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = 'page_size'
    max_page_size = 50


def _service(request) -> ClinicalSessionService:
    company_id = company_id_from(request)
    patients = PatientGate(DjangoPatientRepository(company_id), CustomersAdapter(company_id))
    return ClinicalSessionService(
        DjangoClinicalSessionRepository(company_id), DjangoTreatmentPlanRepository(company_id),
        DjangoEncounterRepository(company_id), patients, PractitionerLookup(company_id),
        ProfessionalLookup(company_id), AgendaAdapter(company_id), user_id=request.user.pk,
        user_name=_user_name(request.user))


class SessionConflict(Conflict):
    """409 que conserva los tipos del cuerpo: DRF convertiría `proforma_id: None` de cada ítem en el texto 'None'."""

    def __init__(self, data: dict):
        super().__init__()
        self.detail = data


def _run(callback):
    try:
        with transaction.atomic():
            return callback()
    except NotPractitioner as exc:
        raise PermissionDenied({'detail': NOT_PRACTITIONER, 'code': 'not_practitioner',
                                'reason': exc.reason}) from exc
    except (ClinicalSessionNotFound, EncounterNotFound, PatientNotFound, TreatmentPlanNotFound) as exc:
        raise NotFound(str(exc) or 'No encontrado.') from exc
    except (ClinicalSessionValidationError, DentalProformaValidationError) as exc:
        raise ValidationError(exc.errors) from exc
    except ClinicalSessionStateError as exc:
        raise SessionConflict({'detail': str(exc), 'code': exc.code, **exc.detail}) from exc
    except PatientArchived as exc:
        raise Conflict({'detail': str(exc), 'code': 'patient_archived'}) from exc


class ClinicalSessionBaseView(APIView):
    required_modules = REQUIRED_MODULES
    permission_classes = [CompanyClinicalPermission]


class EncounterClinicalSessionView(ClinicalSessionBaseView):
    def get(self, request, encounter_id):
        service = _service(request)
        return Response(_run(lambda: service.view(encounter_id)))

    def put(self, request, encounter_id):
        serializer = SessionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        service = _service(request)
        session, created = _run(lambda: service.save_draft(encounter_id, serializer.to_input()))
        return Response(service.serialize([session])[0], status=201 if created else 200)

    def delete(self, request, encounter_id):
        service = _service(request)
        _run(lambda: service.discard(encounter_id))
        return Response(status=204)


class EncounterClinicalSessionConfirmView(ClinicalSessionBaseView):
    def post(self, request, encounter_id):
        service = _service(request)
        session, created = _run(lambda: service.confirm(encounter_id))
        return Response({'session': service.serialize([session])[0], 'created': created})


class InterventionAmendView(ClinicalSessionBaseView):
    def post(self, request, session_id, intervention_id):
        serializer = AmendSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        reason = data.pop('reason')
        service = _service(request)
        session = _run(lambda: service.amend(session_id, intervention_id, data, reason))
        return Response(service.serialize([session], with_amendments=True, appointments=True)[0], status=201)


class PatientEvolutionView(ClinicalSessionBaseView):
    def get(self, request, customer_id):
        service = _service(request)
        rows = _run(lambda: service.evolution_rows(customer_id))
        paginator = EvolutionPagination()
        page = paginator.paginate_queryset(rows, request, view=self)
        sessions = [service.repository.entity(row) for row in page]
        found = service.practitioner()
        response = paginator.get_paginated_response(
            service.serialize(sessions, with_amendments=True, appointments=True))
        response.data['can_write'] = write_block_reason(found) is None
        return response
