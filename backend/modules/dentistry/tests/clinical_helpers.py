"""Ayudas de prueba para sesiones clínicas (PB-ODO-004)."""
from django.utils import timezone

from modules.personnel.infrastructure.django.models import ProfessionalModel, SpecialtyModel

ROOT = '/api/dentistry/'


def link_practitioner(user, professional=None, *, name='Dra. Paz', active=True, specialty=True):
    """Vincula el usuario a un profesional (nuevo o dado) con o sin especialidad activa."""
    company = user.company_id
    professional = professional or ProfessionalModel.objects.create(
        company_id=company, name=name, created_by=1, updated_by=1)
    professional.user_id, professional.active = user.pk, active
    professional.save(update_fields=['user_id', 'active'])
    if specialty:
        professional.specialties.add(SpecialtyModel.objects.create(
            company_id=company, name=f'Odontología {professional.pk}', created_by=1, updated_by=1))
    return professional


def session_url(encounter) -> str:
    return f'{ROOT}encounters/{encounter.pk}/clinical-session/'


def intervention(item_id, **extra) -> dict:
    return {'item_id': str(item_id), 'procedure': 'Procedimiento', **extra}


def save_draft(client, encounter, interventions, attended_at=None):
    return client.put(session_url(encounter), {
        'attended_at': (attended_at or timezone.now()).isoformat(), 'interventions': interventions}, format='json')


def register_session(client, encounter, item_id, **extra):
    """Guarda el borrador con una intervención y lo confirma; devuelve la primera respuesta con error o la final."""
    draft = save_draft(client, encounter, [intervention(item_id, **extra)])
    if draft.status_code >= 400:
        return draft
    return client.post(f'{session_url(encounter)}confirm/')
