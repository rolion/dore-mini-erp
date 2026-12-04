import uuid

from django.db import models

from .clinical_session_models import ClinicalSessionModel
from .encounter_models import EncounterModel


class TreatmentPlanModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company_id = models.UUIDField(db_index=True)
    number = models.CharField(max_length=20)
    version = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=12, default='draft')
    customer_id = models.UUIDField()  # paciente (= cliente); sin FK entre módulos
    patient_name = models.CharField(max_length=150)
    date = models.DateField()
    professional_id = models.UUIDField(null=True, blank=True)
    evaluation_id = models.UUIDField(null=True, blank=True)  # evaluación (odontograma) de referencia
    notes = models.TextField(blank=True, default='')
    proforma_number = models.CharField(max_length=20, blank=True, default='')
    cancellation_reason = models.CharField(max_length=500, blank=True, default='')
    created_by = models.BigIntegerField(null=True, blank=True)
    # Claves de hallazgo cuya sugerencia el odontólogo quitó a mano (la sincronización no las vuelve a proponer).
    dismissed_finding_keys = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'dentistry_treatment_plan'
        ordering = ['-date', '-number', '-version']
        constraints = [
            models.UniqueConstraint(fields=['company_id', 'number', 'version'], name='treatment_plan_number_version'),
        ]
        indexes = [models.Index(fields=['company_id', 'customer_id', 'status'], name='treatment_plan_patient_status')]


class TreatmentPlanItemModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    plan = models.ForeignKey(TreatmentPlanModel, on_delete=models.CASCADE, related_name='items')
    position = models.PositiveIntegerField()
    lineage_id = models.UUIDField()
    service_id = models.UUIDField()
    description = models.CharField(max_length=150)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)
    quantity = models.DecimalField(max_digits=8, decimal_places=2)
    piece = models.PositiveSmallIntegerField(null=True, blank=True)
    surfaces = models.CharField(max_length=10, blank=True, default='')
    phase = models.PositiveSmallIntegerField(default=1)
    planned_sessions = models.PositiveSmallIntegerField(default=1)
    observations = models.CharField(max_length=500, blank=True, default='')
    proforma_line_lineage_id = models.UUIDField(null=True, blank=True)
    # Hallazgo de la evaluación de referencia del que nace el ítem (clave natural: sobrevive a las enmiendas).
    finding_id = models.UUIDField(null=True, blank=True)
    finding_key = models.CharField(max_length=40, blank=True, default='')
    source = models.CharField(max_length=10, default='manual')
    adjusted = models.BooleanField(default=False)

    class Meta:
        db_table = 'dentistry_treatment_plan_item'
        ordering = ['position']
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name='treatment_item_quantity_positive'),
            models.CheckConstraint(condition=models.Q(planned_sessions__gte=1, planned_sessions__lte=99),
                                   name='treatment_item_sessions_range'),
            models.CheckConstraint(condition=models.Q(phase__gte=1, phase__lte=20), name='treatment_item_phase_range'),
            models.UniqueConstraint(fields=['plan', 'lineage_id'], name='treatment_item_lineage_unique'),
            models.UniqueConstraint(fields=['plan', 'finding_key'], condition=models.Q(source='suggested'),
                                    name='treatment_item_suggested_finding_unique'),
        ]


class TreatmentPlanCounterModel(models.Model):
    company_id = models.UUIDField(primary_key=True, db_index=True)
    last_number = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = 'dentistry_treatment_plan_counter'


class TreatmentSessionModel(models.Model):
    """Intervención sobre un ítem (por linaje) dentro de la sesión clínica de una atención (PB-ODO-004).

    Nació en PB-ODO-003 como «sesión realizada»; conserva tabla y nombre. Solo las filas de una sesión confirmada
    cuentan como avance; las de un borrador se reemplazan al guardarlo. Una confirmada nunca se modifica.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company_id = models.UUIDField(db_index=True)
    lineage_id = models.UUIDField()
    customer_id = models.UUIDField()
    encounter = models.ForeignKey(EncounterModel, on_delete=models.PROTECT, related_name='treatment_sessions')
    session = models.ForeignKey(ClinicalSessionModel, on_delete=models.CASCADE, related_name='interventions')
    item_id = models.UUIDField(null=True, blank=True)
    position = models.PositiveSmallIntegerField(default=0)
    piece = models.PositiveSmallIntegerField(null=True, blank=True)
    surfaces = models.CharField(max_length=10, blank=True, default='')
    procedure = models.CharField(max_length=150, blank=True, default='')
    result = models.CharField(max_length=500, blank=True, default='')
    progress = models.CharField(max_length=10, default='continues')
    performed_on = models.DateField()
    notes = models.TextField(blank=True, default='')
    created_by = models.BigIntegerField()
    created_by_name = models.CharField(max_length=150)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'dentistry_treatment_session'
        ordering = ['performed_on', 'created_at', 'id']
        constraints = [
            models.UniqueConstraint(fields=['encounter', 'lineage_id'], name='treatment_session_encounter_item'),
        ]
        indexes = [models.Index(fields=['company_id', 'lineage_id'], name='treatment_session_lineage')]


class TreatmentItemClosureModel(models.Model):
    """Cierre explícito de un ítem (completado o cancelado); único por linaje."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company_id = models.UUIDField(db_index=True)
    lineage_id = models.UUIDField()
    kind = models.CharField(max_length=10)
    reason = models.CharField(max_length=500, blank=True, default='')
    created_by = models.BigIntegerField()
    created_by_name = models.CharField(max_length=150)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'dentistry_treatment_item_closure'
        constraints = [
            models.UniqueConstraint(fields=['company_id', 'lineage_id'], name='treatment_closure_lineage_unique'),
        ]
