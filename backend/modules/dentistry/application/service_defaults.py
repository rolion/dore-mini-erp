"""Caso de uso de la configuración «servicio por diagnóstico» (PB-ODO-003, parte 2)."""
from dataclasses import dataclass
from uuid import UUID

from modules.dentistry.domain.odontogram_catalog import CONDITIONS
from modules.dentistry.domain.service_defaults import (
    UNTREATABLE, Rule, ServiceDefaultsValidationError, ServiceRef, validate_rules,
)


@dataclass(frozen=True)
class RuleInput:
    condition: str
    default_service_id: UUID | None = None
    alternative_service_ids: tuple[UUID, ...] = ()


def _ref_dict(ref: ServiceRef) -> dict:
    return {'id': str(ref.id), 'name': ref.name, 'price': f'{ref.price:.2f}', 'active': ref.active}


class ServiceDefaultsService:
    def __init__(self, repository, services, *, user_id: int | None = None):
        self.repository, self.services, self.user_id = repository, services, user_id

    def _refs(self, ids) -> dict[UUID, ServiceRef]:
        refs = {}
        for service_id in set(ids):
            snapshot = self.services.get(service_id)
            if snapshot is not None:
                refs[service_id] = ServiceRef(snapshot.id, snapshot.name, snapshot.base_price, snapshot.active)
        return refs

    def current(self) -> dict:
        rules = self.repository.rules()
        refs = self._refs([r.default_service_id for r in rules.values() if r.default_service_id]
                          + [a for r in rules.values() for a in r.alternative_ids])
        conditions = []
        for condition in CONDITIONS:
            rule = rules.get(condition.code)
            default = refs.get(rule.default_service_id) if rule and rule.default_service_id else None
            conditions.append({
                'condition': condition.code, 'name': condition.name, 'abbr': condition.abbr,
                'color': condition.color, 'treatable': condition.code not in UNTREATABLE,
                'default_service': _ref_dict(default) if default else None,
                'alternatives': [_ref_dict(refs[a]) for a in (rule.alternative_ids if rule else ()) if a in refs]})
        return {'conditions': conditions}

    def replace(self, items: list[RuleInput]) -> dict:
        """Reemplazo completo e idempotente de la configuración de la empresa."""
        rules = [Rule(i.condition, i.default_service_id, tuple(i.alternative_service_ids)) for i in items]
        refs = self._refs([r.default_service_id for r in rules if r.default_service_id]
                          + [a for r in rules for a in r.alternative_ids])
        errors = validate_rules(rules, refs)
        if any(errors):
            raise ServiceDefaultsValidationError({'items': errors})
        self.repository.replace(rules, self.user_id)
        return self.current()
