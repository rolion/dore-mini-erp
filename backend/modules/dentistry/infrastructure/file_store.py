"""Almacén privado de archivos clínicos (ADR almacenamiento-privado-y-descarga).

`FileSystemStorage` en `settings.CLINICAL_FILES_ROOT`, sin URL: el directorio no se sirve por HTTP y solo se lee
a través de la API autorizada. Las claves son `<empresa>/<documento>/<versión>`, sin datos del usuario.
"""
from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import FileSystemStorage


class FileSystemFileStore:
    def __init__(self, root=None):
        self.storage = FileSystemStorage(location=str(root or settings.CLINICAL_FILES_ROOT), base_url=None)

    @staticmethod
    def key(company_id, document_id, version_id) -> str:
        return f'{company_id}/{document_id}/{version_id}'

    def save(self, key: str, content: bytes) -> None:
        if self.storage.exists(key):  # nunca se sobrescribe un archivo clínico
            raise FileExistsError(key)
        saved = self.storage.save(key, ContentFile(content))
        if saved != key:  # FileSystemStorage renombra si hay colisión; no debe pasar con claves UUID
            self.storage.delete(saved)
            raise FileExistsError(key)

    def open(self, key: str):
        """Archivo binario abierto, o None si no está en disco (EDGE-07)."""
        if not self.storage.exists(key):
            return None
        return self.storage.open(key, 'rb')

    def delete(self, key: str) -> None:
        """Solo para compensar una escritura cuyo registro falló (EDGE-04)."""
        if self.storage.exists(key):
            self.storage.delete(key)
