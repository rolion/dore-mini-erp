"""Public specialty lookups for other business modules."""
from uuid import UUID

from modules.personnel.application.profiles import SaveProfile
from modules.personnel.domain.profiles import ProfileValidationError
from modules.personnel.infrastructure.django.models import ProfessionalModel, SpecialtyModel
from modules.personnel.infrastructure.django.repositories import DjangoProfileRepository
from shared import module_gate


def specialty_is_available(company_id: UUID, specialty_id: UUID) -> bool:
    if not module_gate.is_enabled(company_id, 'personnel'):
        return False
    return SpecialtyModel.objects.filter(company_id=company_id, id=specialty_id, active=True).exists()


def specialty_names(company_id: UUID, ids: set[UUID]) -> dict[UUID, str]:
    if not ids:
        return {}
    return dict(SpecialtyModel.objects.filter(company_id=company_id, id__in=ids).values_list('id', 'name'))


def ensure_specialties(company_id: UUID, names, actor_id: int) -> tuple[dict[str, UUID], list[str]]:
    """Especialidades activas por nombre (clave en minúsculas); crea las que falten. Vacío si Personal está apagado.

    Los nombres de más de 150 caracteres se cortan a 150 (la clave es el nombre cortado). Devuelve
    `(ids por nombre, nombres creados)`; un nombre que aun así no pase la validación se omite. Lo usa la importación
    de diagnósticos de Odontología.
    """
    wanted = {}
    for name in names:
        clean = ' '.join(str(name or '').split())[:150].rstrip()
        if clean:
            wanted.setdefault(clean.lower(), clean)
    if not wanted or not module_gate.is_enabled(company_id, 'personnel'):
        return {}, []
    found: dict[str, UUID] = {}
    for row in SpecialtyModel.objects.filter(company_id=company_id, active=True).order_by('name', 'id'):
        found.setdefault(' '.join(row.name.split()).lower(), row.id)
    created = []
    save = SaveProfile(DjangoProfileRepository(company_id), users=None)
    for key, name in wanted.items():
        if key not in found:
            try:
                found[key] = save.execute('specialties', {'name': name}, actor_id).id
            except ProfileValidationError:
                continue
            created.append(name)
    return {key: found[key] for key in wanted if key in found}, created


def professional_names(company_id: UUID, ids: set[UUID]) -> dict[UUID, str]:
    if not ids:
        return {}
    return dict(ProfessionalModel.objects.filter(company_id=company_id, id__in=ids).values_list('id', 'name'))


def professional_exists(company_id: UUID, professional_id: UUID) -> bool:
    return ProfessionalModel.objects.filter(company_id=company_id, id=professional_id).exists()


def practitioner_for_user(company_id: UUID, user_id: int | None) -> dict | None:
    """Profesional vinculado a un usuario de la empresa (o None), con su estado y si tiene especialidad activa."""
    if user_id is None:
        return None
    row = ProfessionalModel.objects.filter(company_id=company_id, user_id=user_id).first()
    if row is None:
        return None
    return {'id': row.id, 'name': row.name, 'active': row.active,
            'has_specialty': row.specialties.filter(company_id=company_id, active=True).exists()}
