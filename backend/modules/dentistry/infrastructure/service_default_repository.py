from uuid import UUID

from django.db import transaction

from modules.dentistry.domain.service_defaults import Rule
from modules.dentistry.infrastructure.service_default_models import ServiceDefaultAlternativeModel, ServiceDefaultModel


class DjangoServiceDefaultRepository:
    """Toda consulta filtra por la empresa recibida."""

    def __init__(self, company_id: UUID):
        self.company_id = company_id

    def rules(self) -> dict[str, Rule]:
        rows = ServiceDefaultModel.objects.filter(company_id=self.company_id).prefetch_related('alternatives')
        return {r.condition: Rule(r.condition, r.default_service_id,
                                  tuple(a.service_id for a in r.alternatives.all())) for r in rows}

    def replace(self, rules: list[Rule], user_id: int | None) -> None:
        """Reemplazo completo e idempotente: lo que no viene se elimina; una regla vacía no se guarda."""
        with transaction.atomic():
            keep = [r for r in rules if r.default_service_id or r.alternative_ids]
            ServiceDefaultModel.objects.select_for_update().filter(company_id=self.company_id).exclude(
                condition__in=[r.condition for r in keep]).delete()
            for rule in keep:
                row, _ = ServiceDefaultModel.objects.update_or_create(
                    company_id=self.company_id, condition=rule.condition,
                    defaults={'default_service_id': rule.default_service_id, 'updated_by': user_id})
                row.alternatives.all().delete()
                ServiceDefaultAlternativeModel.objects.bulk_create([
                    ServiceDefaultAlternativeModel(rule=row, position=i, service_id=service_id)
                    for i, service_id in enumerate(rule.alternative_ids)])
