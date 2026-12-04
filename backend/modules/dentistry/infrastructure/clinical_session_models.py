import uuid

from django.db import models

from .encounter_models import EncounterModel


class ClinicalSessionModel(models.Model):
    """Sesión clínica de una atención (PB-ODO-004): cabecera de las intervenciones; una por atención."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company_id = models.UUIDField(db_index=True)
    encounter = models.OneToOneField(EncounterModel, on_delete=models.PROTECT, related_name='clinical_session')
    appointment_id = models.UUIDField()
    customer_id = models.UUIDField()
    status = models.CharField(max_length=10, default='draft')
    attended_at = models.DateTimeField()
    professional_id = models.UUIDField(null=True, blank=True)  # ejecutor: se fija al confirmar
    created_by = models.BigIntegerField(null=True, blank=True)
    created_by_name = models.CharField(max_length=150, blank=True, default='')
    confirmed_by = models.BigIntegerField(null=True, blank=True)
    confirmed_by_name = models.CharField(max_length=150, blank=True, default='')
    confirmed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'dentistry_clinical_session'
        ordering = ['-attended_at', 'id']
        indexes = [models.Index(fields=['company_id', 'customer_id', 'status', 'attended_at'],
                                name='clinical_session_patient')]


class InterventionAmendmentModel(models.Model):
    """Enmienda de una intervención confirmada; append-only (el original nunca cambia)."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company_id = models.UUIDField(db_index=True)
    intervention = models.ForeignKey('dentistry.TreatmentSessionModel', on_delete=models.PROTECT,
                                     related_name='amendments')
    reason = models.CharField(max_length=500)
    before = models.JSONField()
    after = models.JSONField()
    author_id = models.BigIntegerField(null=True, blank=True)
    author_name = models.CharField(max_length=150)
    created_at = models.DateTimeField()

    class Meta:
        db_table = 'dentistry_intervention_amendment'
        ordering = ['created_at', 'id']
