from django.db import transaction
from django.db.models import Q
from rest_framework import serializers
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from config.permissions import CompanyClinicalPermission
from modules.dentistry.application.treatment_plans import ItemInput, PlanInput, TreatmentPlanService
from modules.dentistry.domain.encounter import EncounterNotFound
from modules.dentistry.domain.patient import PatientArchived, PatientNotFound
from modules.dentistry.domain.proforma import DentalProformaStateError, DentalProformaValidationError
from modules.dentistry.domain.treatment_plan import (
    MAX_NOTES, MAX_OBSERVATIONS, MAX_REASON, STATUSES, TreatmentPlanNotFound, TreatmentPlanStateError,
    TreatmentPlanValidationError,
)
from modules.dentistry.infrastructure.adapters import CustomersAdapter, PatientGate, ProfessionalLookup, ServiceLookup
from modules.dentistry.infrastructure.diagnosis_repository import DjangoDiagnosisRepository
from modules.dentistry.infrastructure.encounter_repository import DjangoEncounterRepository
from modules.dentistry.infrastructure.repository import DjangoPatientRepository
from modules.dentistry.infrastructure.service_default_repository import DjangoServiceDefaultRepository
from modules.dentistry.infrastructure.treatment_plan_repository import DjangoTreatmentPlanRepository, to_domain
from shared.tenancy import company_id_from

from .proforma_views import REQUIRED_MODULES, Conflict, ProformaPagination, _service as proforma_service, _user_name


class ItemInputSerializer(serializers.Serializer):
    id = serializers.UUIDField(required=False)
    service_id = serializers.UUIDField(required=False)
    quantity = serializers.DecimalField(max_digits=8, decimal_places=2)
    piece = serializers.IntegerField(required=False, allow_null=True, default=None)
    surfaces = serializers.ListField(child=serializers.CharField(max_length=2), required=False, default=list,
                                     max_length=7)
    phase = serializers.IntegerField(required=False, default=1)
    planned_sessions = serializers.IntegerField(required=False, default=1)
    observations = serializers.CharField(required=False, allow_blank=True, default='', max_length=MAX_OBSERVATIONS)
    finding_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    source = serializers.ChoiceField(choices=('manual', 'suggested'), required=False, default='manual')


class PlanInputSerializer(serializers.Serializer):
    date = serializers.DateField()
    professional_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    evaluation_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    notes = serializers.CharField(required=False, allow_blank=True, default='', max_length=MAX_NOTES)
    items = ItemInputSerializer(many=True, max_length=300)
    # El paciente sale de la URL: cualquier `customer_id` del cuerpo se ignora.

    def to_input(self) -> PlanInput:
        data = self.validated_data
        items = [ItemInput(quantity=i['quantity'], id=i.get('id'), service_id=i.get('service_id'), piece=i['piece'],
                           surfaces=tuple(i['surfaces']), phase=i['phase'], planned_sessions=i['planned_sessions'],
                           observations=i['observations'], finding_id=i['finding_id'], source=i['source'])
                 for i in data['items']]
        return PlanInput(data['date'], data['professional_id'], data['evaluation_id'], data['notes'], items)


class SyncSerializer(serializers.Serializer):
    evaluation_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    resolutions = serializers.DictField(child=serializers.ChoiceField(choices=('keep', 'remove')), required=False,
                                        default=dict)


class ReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, default='', max_length=MAX_REASON)


class SessionSerializer(serializers.Serializer):
    item_id = serializers.UUIDField()
    notes = serializers.CharField(required=False, allow_blank=True, default='', max_length=500)


def _service(request) -> TreatmentPlanService:
    company_id = company_id_from(request)
    patients = PatientGate(DjangoPatientRepository(company_id), CustomersAdapter(company_id))
    return TreatmentPlanService(
        DjangoTreatmentPlanRepository(company_id), ServiceLookup(company_id), patients, ProfessionalLookup(company_id),
        proforma_service(request), DjangoEncounterRepository(company_id), user_id=request.user.pk,
        user_name=_user_name(request.user), defaults=DjangoServiceDefaultRepository(company_id),
        diagnoses=DjangoDiagnosisRepository(company_id))


def _run(callback):
    try:
        with transaction.atomic():
            return callback()
    except (TreatmentPlanNotFound, PatientNotFound, EncounterNotFound) as exc:
        raise NotFound(str(exc) or 'No encontrado.') from exc
    except (TreatmentPlanValidationError, DentalProformaValidationError) as exc:
        raise ValidationError(exc.errors) from exc
    except TreatmentPlanStateError as exc:
        raise Conflict({'detail': str(exc), 'code': exc.code, **exc.detail}) from exc
    except (DentalProformaStateError, PatientArchived) as exc:
        raise Conflict({'detail': str(exc), 'code': 'invalid_state'}) from exc


class PlanView(APIView):
    required_modules = REQUIRED_MODULES
    permission_classes = [CompanyClinicalPermission]


def _paginate(view, request, rows, service):
    paginator = ProformaPagination()
    page = paginator.paginate_queryset(rows, request, view=view)
    return paginator.get_paginated_response(service.summaries([to_domain(r) for r in page]))


class PlanListView(PlanView):
    def get(self, request):
        status = request.query_params.get('status', '')
        if status and status not in STATUSES:
            raise ValidationError({'status': ['Estado inválido.']})
        service = _service(request)
        rows = service.repository.latest_rows()
        if status:
            rows = rows.filter(status=status)
        patient = request.query_params.get('patient', '')
        if patient:
            try:
                rows = rows.filter(customer_id=serializers.UUIDField().to_internal_value(patient))
            except serializers.ValidationError as exc:
                raise ValidationError({'patient': ['Paciente inválido.']}) from exc
        search = request.query_params.get('q', '').strip()[:100]
        if search:
            rows = rows.filter(Q(number__icontains=search) | Q(patient_name__icontains=search))
        return _paginate(self, request, rows.order_by('-date', '-number'), service)


class PatientPlanListCreateView(PlanView):
    def get(self, request, customer_id):
        service = _service(request)
        _run(lambda: DjangoPatientRepository(company_id_from(request)).get(customer_id))  # 404 si es ajeno
        return _paginate(self, request, service.repository.latest_rows().filter(customer_id=customer_id)
                         .order_by('-date', '-number'), service)

    def post(self, request, customer_id):
        serializer = PlanInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        service = _service(request)
        plan = _run(lambda: service.create(customer_id, serializer.to_input()))
        return Response(service.detail(plan), status=201)


class PlanDetailView(PlanView):
    def get(self, request, plan_id):
        service = _service(request)
        return Response(service.detail(_run(lambda: service.get(plan_id))))

    def put(self, request, plan_id):
        serializer = PlanInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        service = _service(request)
        plan = _run(lambda: service.update(plan_id, serializer.to_input()))
        return Response(service.detail(plan))


class PlanActionView(PlanView):
    action = ''

    def post(self, request, plan_id):
        service = _service(request)
        reason = ''
        if self.action == 'cancel':
            body = ReasonSerializer(data=request.data)
            body.is_valid(raise_exception=True)
            reason = body.validated_data['reason']
        operations = {'confirm': lambda: service.confirm(plan_id), 'cancel': lambda: service.cancel(plan_id, reason),
                      'revision': lambda: service.revision(plan_id),
                      'generate_proforma': lambda: service.generate_proforma(plan_id)}
        plan = _run(operations[self.action])
        created = self.action in ('revision', 'generate_proforma')
        return Response(service.detail(plan), status=201 if created else 200)


class PlanItemActionView(PlanView):
    action = ''

    def post(self, request, plan_id, item_id):
        service = _service(request)
        body = ReasonSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        if self.action == 'complete':
            plan = _run(lambda: service.complete_item(plan_id, item_id))
        else:
            plan = _run(lambda: service.cancel_item(plan_id, item_id, body.validated_data['reason']))
        return Response(service.detail(plan))


class EncounterItemsView(PlanView):
    def get(self, request, encounter_id):
        service = _service(request)
        return Response({'items': _run(lambda: service.encounter_items(encounter_id))})


class EncounterSessionView(PlanView):
    def post(self, request, encounter_id):
        serializer = SessionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        service = _service(request)
        row, created = _run(lambda: service.register_session(
            encounter_id, serializer.validated_data['item_id'], serializer.validated_data['notes']))
        return Response({'id': str(row.id), 'encounter_id': str(row.encounter_id),
                         'item_lineage_id': str(row.lineage_id), 'performed_on': row.performed_on.isoformat(),
                         'notes': row.notes, 'created': created}, status=201 if created else 200)


class PatientSuggestionsView(PlanView):
    """Sugerencias de ítems desde una evaluación confirmada (solo lectura; el backend revalida al guardar)."""

    def get(self, request, customer_id):
        service = _service(request)
        try:
            evaluation_id = serializers.UUIDField().to_internal_value(request.query_params.get('evaluation_id', ''))
        except serializers.ValidationError as exc:
            raise ValidationError({'evaluation_id': ['Evaluación inválida.']}) from exc
        _run(lambda: DjangoPatientRepository(company_id_from(request)).get(customer_id))  # 404 si es ajeno
        return Response(_run(lambda: service.suggestions(customer_id, evaluation_id)))


class PlanSyncView(PlanView):
    """Revisión y aplicación de los cambios del odontograma sobre un plan en borrador."""

    def get(self, request, plan_id):
        service = _service(request)
        raw = request.query_params.get('evaluation_id')
        try:
            evaluation_id = serializers.UUIDField().to_internal_value(raw) if raw else None
        except serializers.ValidationError as exc:
            raise ValidationError({'evaluation_id': ['Evaluación inválida.']}) from exc
        return Response(_run(lambda: service.sync_preview(plan_id, evaluation_id)))

    def post(self, request, plan_id):
        body = SyncSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        service = _service(request)
        resolutions = {serializers.UUIDField().to_internal_value(k): v
                       for k, v in body.validated_data['resolutions'].items()}
        plan = _run(lambda: service.sync_apply(plan_id, body.validated_data['evaluation_id'], resolutions))
        return Response(service.detail(plan))
