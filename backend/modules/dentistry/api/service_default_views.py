from django.db import transaction
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from config.permissions import CompanyClinicalPermission
from modules.dentistry.application.service_defaults import RuleInput, ServiceDefaultsService
from modules.dentistry.domain.service_defaults import ServiceDefaultsValidationError
from modules.dentistry.infrastructure.adapters import ServiceLookup
from modules.dentistry.infrastructure.service_default_repository import DjangoServiceDefaultRepository
from shared.tenancy import company_id_from

from .proforma_views import REQUIRED_MODULES


class RuleSerializer(serializers.Serializer):
    condition = serializers.CharField(max_length=20)
    default_service_id = serializers.UUIDField(required=False, allow_null=True, default=None)
    alternative_service_ids = serializers.ListField(child=serializers.UUIDField(), required=False, default=list,
                                                    max_length=50)


class ServiceDefaultsSerializer(serializers.Serializer):
    items = RuleSerializer(many=True, max_length=50)

    def to_input(self) -> list[RuleInput]:
        return [RuleInput(i['condition'], i['default_service_id'], tuple(i['alternative_service_ids']))
                for i in self.validated_data['items']]


def _service(request) -> ServiceDefaultsService:
    company_id = company_id_from(request)
    return ServiceDefaultsService(DjangoServiceDefaultRepository(company_id), ServiceLookup(company_id),
                                  user_id=request.user.pk)


class ServiceDefaultsView(APIView):
    """Servicio predeterminado por condición del odontograma (solo acceso clínico, como el resto de Odontología)."""
    required_modules = REQUIRED_MODULES
    permission_classes = [CompanyClinicalPermission]

    def get(self, request):
        return Response(_service(request).current())

    def put(self, request):
        serializer = ServiceDefaultsSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        service = _service(request)
        try:
            with transaction.atomic():
                return Response(service.replace(serializer.to_input()))
        except ServiceDefaultsValidationError as exc:
            raise ValidationError(exc.errors) from exc
