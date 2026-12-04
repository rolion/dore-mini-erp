"""Casos de uso de documentos clínicos (PB-ODO-005).

Orden de escritura (ADR §5): validar metadatos, vínculo y archivo → guardar el archivo → registrar. Si el registro
falla se borra el archivo escrito (EDGE-04): un rechazo nunca deja documento ni versión.
"""
import hashlib
from dataclasses import dataclass
from datetime import date
from uuid import UUID, uuid4

from modules.dentistry.domain.clinical_documents import (
    ClinicalDocumentFileMissing, ClinicalDocumentValidationError, clean_filename, next_version, policy,
    validate_classification, validate_file, validate_metadata,
)
from modules.dentistry.domain.patient import PatientArchived


@dataclass(frozen=True)
class UploadedFile:
    filename: str
    content: bytes  # como mucho MAX_BYTES + 1: la vista corta la lectura


@dataclass(frozen=True)
class NewDocumentInput:
    doc_type: str
    title: str
    study_date: date | None
    description: str = ''
    link_type: str = ''
    link_id: UUID | None = None


@dataclass(frozen=True)
class ReplaceInput:
    title: str
    study_date: date | None
    expected_version: int
    description: str = ''


def _version_dict(version) -> dict:
    return {
        'id': str(version.id), 'version': version.version, 'title': version.title,
        'study_date': version.study_date.isoformat(), 'description': version.description,
        'original_filename': version.original_filename, 'content_type': version.content_type,
        'size_bytes': version.size_bytes, 'uploaded_by_name': version.uploaded_by_name,
        'uploaded_at': version.uploaded_at.isoformat(),
        'replaces_id': str(version.replaces_id) if version.replaces_id else None,
    }


class ClinicalDocumentService:
    def __init__(self, repository, store, patients, *, user_id=None, user_name='', today: date | None = None):
        self.repository, self.store, self.patients = repository, store, patients
        self.user_id, self.user_name, self.today = user_id, user_name, today

    # --- Lectura ---------------------------------------------------------------------------------------------

    @staticmethod
    def policy() -> dict:
        return policy()

    def require_patient(self, customer_id):
        return self.patients.get(customer_id)  # PatientNotFound si no existe o es de otra empresa (EDGE-06)

    def summaries(self, documents, *, with_versions=False) -> list[dict]:
        documents = list(documents)
        versions = self.repository.versions([d.id for d in documents])
        links = self.repository.link_labels({(d.link_type, d.link_id) for d in documents if d.link_type})
        result = []
        for document in documents:
            document_versions = versions.get(document.id, [])
            link = links.get((document.link_type, document.link_id)) if document.link_type else None
            if document.link_type and link is None:
                link = {'type': document.link_type, 'id': str(document.link_id), 'label': '', 'date': None}
            item = {
                'id': str(document.id), 'customer_id': str(document.customer_id), 'doc_type': document.doc_type,
                'link': link, 'versions_count': len(document_versions),
                'current': _version_dict(document_versions[0]) if document_versions else None,
                'created_at': document.created_at.isoformat(),
            }
            if with_versions:
                item['versions'] = [_version_dict(v) for v in document_versions]
            result.append(item)
        return result

    def detail(self, document_id) -> dict:
        document = self.repository.get(document_id)
        data = self.summaries([document], with_versions=True)[0]
        data['patient_active'] = self.require_patient(document.customer_id).active
        return data

    def list_documents(self, customer_id, *, doc_type='', study_from=None, study_to=None, link_type='', link_id=None):
        """Documentos del paciente filtrados (API-02); consulta paginable, ordenada por fecha del estudio."""
        self.require_patient(customer_id)
        return self.repository.for_patient(customer_id, doc_type=doc_type, study_from=study_from, study_to=study_to,
                                           link_type=link_type, link_id=link_id)

    def link_options(self, customer_id) -> list[dict]:
        self.require_patient(customer_id)
        return self.repository.link_options(customer_id)

    def open_file(self, document_id, version_id):
        """(versión, archivo abierto); ClinicalDocumentFileMissing si el archivo no está (EDGE-07)."""
        version = self.repository.get_version(document_id, version_id)
        handle = self.store.open(version.storage_key)
        if handle is None:
            raise ClinicalDocumentFileMissing('El archivo no está disponible.')
        return version, handle

    # --- Escritura (llamar dentro de una transacción) ---------------------------------------------------------

    def _require_active(self, customer_id):
        if not self.require_patient(customer_id).active:
            raise PatientArchived('Reactiva el perfil odontológico antes de adjuntar documentos.')

    def _version_data(self, document_id, upload: UploadedFile, metadata, file_format) -> dict:
        version_id = uuid4()
        return {
            'document_id': document_id, 'version_id': version_id, 'title': metadata.title,
            'study_date': metadata.study_date, 'description': metadata.description,
            'original_filename': clean_filename(upload.filename), 'content_type': file_format.content_type,
            'size_bytes': len(upload.content), 'sha256': hashlib.sha256(upload.content).hexdigest(),
            'storage_key': self.store.key(self.repository.company_id, document_id, version_id),
            'uploaded_by': self.user_id, 'uploaded_by_name': self.user_name,
        }

    def _store_then(self, data: dict, content: bytes, register):
        self.store.save(data['storage_key'], content)
        try:
            return register()
        except BaseException:
            self.store.delete(data['storage_key'])  # EDGE-04: sin archivo huérfano
            raise

    def upload(self, customer_id, upload: UploadedFile | None, payload: NewDocumentInput) -> dict:
        self._require_active(customer_id)
        validate_classification(payload.doc_type, payload.link_type, payload.link_id)
        metadata = validate_metadata(payload.title, payload.study_date, payload.description, self.today)
        if payload.link_type and not self.repository.link_exists(payload.link_type, payload.link_id, customer_id):
            raise ClinicalDocumentValidationError({'link': ['El vínculo no pertenece a este paciente.']})
        file_format = self._validate_upload(upload)
        data = self._version_data(uuid4(), upload, metadata, file_format)
        document = self._store_then(data, upload.content, lambda: self.repository.create(
            customer_id=customer_id, doc_type=payload.doc_type, link_type=payload.link_type,
            link_id=payload.link_id, version_data=data))
        return self.summaries([document])[0]

    def replace(self, document_id, upload: UploadedFile | None, payload: ReplaceInput) -> dict:
        document = self.repository.get(document_id, locked=True)
        self._require_active(document.customer_id)
        metadata = validate_metadata(payload.title, payload.study_date, payload.description, self.today)
        number = next_version(document.current_version, payload.expected_version)
        file_format = self._validate_upload(upload)
        previous = self.repository.current_version(document)
        data = self._version_data(document.id, upload, metadata, file_format)
        self._store_then(data, upload.content,
                         lambda: self.repository.add_version(document, number, previous, data))
        return self.detail(document.id)

    @staticmethod
    def _validate_upload(upload: UploadedFile | None):
        if upload is None:
            raise ClinicalDocumentValidationError({'file': ['Selecciona un archivo.']})
        return validate_file(upload.filename, len(upload.content), upload.content[:16])
