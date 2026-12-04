import uuid

from django.db import models


class ServiceDefaultModel(models.Model):
    """Servicio predeterminado de una condición del odontograma, por empresa (PB-ODO-003, parte 2).

    Sin uso desde v4 (ADR `diagnostico-unica-fuente`): se conserva para no perder datos ni migrar; se elimina en una
    limpieza posterior con su propia migración.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company_id = models.UUIDField(db_index=True)
    condition = models.CharField(max_length=20)
    default_service_id = models.UUIDField(null=True, blank=True)  # servicio de Servicios; sin FK entre módulos
    updated_by = models.BigIntegerField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'dentistry_service_default'
        constraints = [
            models.UniqueConstraint(fields=['company_id', 'condition'], name='dentistry_service_default_condition'),
        ]


class ServiceDefaultAlternativeModel(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    rule = models.ForeignKey(ServiceDefaultModel, on_delete=models.CASCADE, related_name='alternatives')
    position = models.PositiveIntegerField()
    service_id = models.UUIDField()

    class Meta:
        db_table = 'dentistry_service_default_alternative'
        ordering = ['position']
        constraints = [
            models.UniqueConstraint(fields=['rule', 'service_id'], name='dentistry_service_default_alt_unique'),
        ]
