import uuid

from django.db import models


class ClinicalDocumentModel(models.Model):
    """Documento clínico de un paciente (PB-ODO-005). Tipo y vínculo no cambian; el archivo vive en sus versiones."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    company_id = models.UUIDField(db_index=True)
    customer_id = models.UUIDField()  # paciente (= cliente); sin FK entre módulos
    doc_type = models.CharField(max_length=20)
    link_type = models.CharField(max_length=20, blank=True, default='')  # '' = sin vínculo
    link_id = models.UUIDField(null=True, blank=True)
    current_version = models.PositiveIntegerField(default=1)
    current_study_date = models.DateField()  # de la versión vigente, para ordenar y filtrar sin subconsultas
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'dentistry_clinical_document'
        ordering = ['-current_study_date', '-updated_at', 'id']
        indexes = [
            models.Index(fields=['company_id', 'customer_id', 'current_study_date'],
                         name='dentistry_clin_doc_patient'),
            models.Index(fields=['company_id', 'link_type', 'link_id'], name='dentistry_clin_doc_link'),
        ]


class ClinicalDocumentVersionModel(models.Model):
    """Versión inmutable de un documento: solo se agregan (INV-04)."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    document = models.ForeignKey(ClinicalDocumentModel, on_delete=models.PROTECT, related_name='versions')
    company_id = models.UUIDField(db_index=True)
    version = models.PositiveIntegerField()
    replaces = models.OneToOneField('self', null=True, blank=True, on_delete=models.PROTECT,
                                    related_name='replaced_by')
    title = models.CharField(max_length=120)
    study_date = models.DateField()
    description = models.TextField(blank=True, default='')
    original_filename = models.CharField(max_length=255)
    content_type = models.CharField(max_length=40)
    size_bytes = models.PositiveIntegerField()
    sha256 = models.CharField(max_length=64)
    storage_key = models.CharField(max_length=200, unique=True)
    uploaded_by = models.PositiveBigIntegerField()
    uploaded_by_name = models.CharField(max_length=150)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'dentistry_clinical_document_version'
        ordering = ['-version']
        constraints = [
            models.UniqueConstraint(fields=['document', 'version'], name='dentistry_clin_doc_version_unique'),
        ]
