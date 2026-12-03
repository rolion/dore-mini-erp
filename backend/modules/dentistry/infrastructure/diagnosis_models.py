import uuid

from django.db import models


class DiagnosisModel(models.Model):
    """Diagnóstico posible por pieza, condición y superficies, con servicio opcional, por empresa (PB-ODO-003, v2)."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company_id = models.UUIDField(db_index=True)
    piece = models.PositiveSmallIntegerField()
    condition = models.CharField(max_length=20)
    surfaces = models.CharField(max_length=10, blank=True, default='')
    diagnosis = models.CharField(max_length=500)
    diagnosis_key = models.CharField(max_length=500)  # texto normalizado (minúsculas, espacios simples)
    service_id = models.UUIDField(null=True, blank=True)  # servicio de Servicios; sin FK entre módulos
    created_by = models.BigIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'dentistry_diagnosis'
        ordering = ['piece', 'condition', 'surfaces', 'diagnosis']
        indexes = [models.Index(fields=['company_id', 'piece'], name='dentistry_diagnosis_piece')]
        constraints = [
            models.UniqueConstraint(fields=['company_id', 'piece', 'condition', 'surfaces', 'diagnosis_key'],
                                    name='dentistry_diagnosis_unique'),
        ]
