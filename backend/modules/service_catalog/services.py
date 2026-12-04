"""Fachada pública: DTO inmutable para snapshots de consumidores futuros; lecturas siempre por empresa."""
from dataclasses import dataclass
from decimal import Decimal
from uuid import UUID

from modules.service_catalog.application.services import ServiceCatalog
from modules.service_catalog.domain.service import ServiceValidationError
from modules.service_catalog.infrastructure.adapters import PersonnelSpecialties
from modules.service_catalog.infrastructure.django.repositories import DjangoServiceRepository
from shared import module_gate


@dataclass(frozen=True)
class ServiceSnapshot:
    id: UUID
    name: str
    code: str
    base_price: Decimal
    duration_minutes: int
    active: bool
    specialty_id: UUID | None


def get_service(company_id: UUID, service_id: UUID) -> ServiceSnapshot | None:
    if not module_gate.is_enabled(company_id, 'services'):
        return None
    service = DjangoServiceRepository(company_id).get(service_id)
    if service is None:
        return None
    return ServiceSnapshot(service.id, service.name, service.code, service.base_price,
                           service.duration_minutes, service.active, service.specialty_id)


def get_service_for_new_use(company_id: UUID, service_id: UUID) -> ServiceSnapshot | None:
    service = get_service(company_id, service_id)
    return service if service and service.active else None


def _snapshot(service) -> ServiceSnapshot:
    return ServiceSnapshot(service.id, service.name, service.code, service.base_price,
                           service.duration_minutes, service.active, service.specialty_id)


def active_services_by_names(company_id: UUID, names, *, include_inactive: bool = False) -> dict[str, ServiceSnapshot]:
    """Servicios cuyo nombre coincide (sin distinguir mayúsculas ni espacios extremos); clave en minúsculas.

    Por defecto solo activos; con `include_inactive` también los inactivos (para no duplicar un nombre al crear).
    """
    wanted = {str(name).strip().lower() for name in names if str(name).strip()}
    if not wanted or not module_gate.is_enabled(company_id, 'services'):
        return {}
    services = DjangoServiceRepository(company_id).list(active=None if include_inactive else True)
    found: dict[str, ServiceSnapshot] = {}
    for service in services[0:len(services)]:
        key = service.name.strip().lower()
        if key in wanted and (key not in found or (service.active and not found[key].active)):
            found[key] = _snapshot(service)
    return found


def create_service(company_id: UUID, *, name: str, base_price: Decimal, duration_minutes: int,
                   specialty_id: UUID | None = None) -> ServiceSnapshot | None:
    """Crea un servicio activo con las mismas reglas que el catálogo.

    None si el módulo Servicios está apagado o los datos no pasan esas reglas (nombre, precio, duración, especialidad).
    """
    if not module_gate.is_enabled(company_id, 'services'):
        return None
    catalog = ServiceCatalog(DjangoServiceRepository(company_id), PersonnelSpecialties(company_id))
    try:
        service = catalog.create(name=name, base_price=base_price, duration_minutes=duration_minutes,
                                 specialty_id=specialty_id)
    except ServiceValidationError:
        return None
    return _snapshot(service)
