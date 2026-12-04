"""Casos de uso del catálogo de diagnósticos e importación CSV (PB-ODO-003, v2)."""
from dataclasses import dataclass, replace
from uuid import UUID

from modules.dentistry.domain.diagnoses import (
    DiagnosisData, DiagnosisValidationError, normalize_text, parse_rows, validate,
)
from modules.dentistry.domain.service_defaults import ServiceRef


@dataclass(frozen=True)
class DiagnosisInput:
    piece: int
    condition: str
    surfaces: tuple[str, ...]
    diagnosis: str
    service_id: UUID | None = None


def _ref_dict(ref: ServiceRef | None) -> dict | None:
    if ref is None:
        return None
    return {'id': str(ref.id), 'name': ref.name, 'price': f'{ref.price:.2f}', 'active': ref.active}


class DiagnosisService:
    def __init__(self, repository, services, *, user_id: int | None = None, specialties=None):
        self.repository, self.services, self.user_id = repository, services, user_id
        self.specialties = specialties

    def _refs(self, ids) -> dict[UUID, ServiceRef]:
        refs = {}
        for service_id in {i for i in ids if i}:
            snapshot = self.services.get(service_id)
            if snapshot is not None:
                refs[service_id] = ServiceRef(snapshot.id, snapshot.name, snapshot.base_price, snapshot.active)
        return refs

    def rows(self, rows) -> list[dict]:
        rows = list(rows)
        refs = self._refs(r.service_id for r in rows)
        return [self._dict(r, refs.get(r.service_id) if r.service_id else None) for r in rows]

    @staticmethod
    def _dict(row, service: ServiceRef | None) -> dict:
        return {'id': str(row.id), 'piece': row.piece, 'condition': row.condition, 'surfaces': list(row.surfaces),
                'diagnosis': row.diagnosis, 'service': _ref_dict(service)}

    def _data(self, data: DiagnosisInput) -> DiagnosisData:
        usable = None
        if data.service_id:
            usable = self.services.for_new_use(data.service_id) is not None
        clean, errors = validate(data.piece, data.condition, list(data.surfaces), data.diagnosis, service_usable=usable)
        if errors:
            raise DiagnosisValidationError(errors)
        return replace(clean, service_id=data.service_id)

    def create(self, data: DiagnosisInput) -> dict:
        row = self.repository.create(self._data(data), self.user_id)
        return self.rows([row])[0]

    def update(self, diagnosis_id: UUID, data: DiagnosisInput) -> dict | None:
        row = self.repository.get(diagnosis_id)
        if row is None:
            return None
        return self.rows([self.repository.update(row, self._data(data))])[0]

    def delete(self, diagnosis_id: UUID) -> bool:
        row = self.repository.get(diagnosis_id)
        if row is None:
            return False
        self.repository.delete(row)
        return True

    def _create_missing_services(self, valid, known: dict) -> tuple[list[str], list[str]]:
        """Crea los servicios nombrados que no existen (ni inactivos) con precio y duración del CSV (INV-15)."""
        first: dict[str, object] = {}
        for row in valid:
            key = row.service_name.lower()
            if row.service_name and key not in known and key not in first and row.price is not None and row.duration:
                first[key] = row
        if not first:
            return [], []
        specialty_ids, specialties_created = {}, []
        if self.specialties is not None:
            specialty_ids, specialties_created = self.specialties.ensure({row.specialty for row in first.values()})
        created = []
        for key, row in first.items():
            snapshot = self.services.create(row.service_name, row.price, row.duration,
                                            specialty_ids.get(row.specialty.lower()) if row.specialty else None)
            if snapshot is not None:
                known[key] = snapshot
                created.append(snapshot.name)
        return sorted(created, key=str.lower), sorted(specialties_created, key=str.lower)

    def import_rows(self, raw_rows: list[dict]) -> dict:
        """Crea solo claves nuevas y enlaza servicios activos por nombre; crea los servicios faltantes si el archivo
        trae precio y duración, sin tocar los existentes; informa omitidas y no encontrados (INV-14, INV-15)."""
        valid, skipped = parse_rows(raw_rows)
        known = self.services.active_by_names({row.service_name for row in valid if row.service_name},
                                              include_inactive=True)
        services_created, specialties_created = self._create_missing_services(valid, known)
        services = {key: snapshot for key, snapshot in known.items() if snapshot.active}
        existing = self.repository.keys()
        seen: set[tuple] = set()
        new: list[DiagnosisData] = []
        not_found: set[str] = set()
        duplicates = 0
        for row in valid:
            data = row.data
            key = (data.piece, data.condition, data.surfaces, normalize_text(data.diagnosis).lower())
            if key in existing or key in seen:
                duplicates += 1
                continue
            seen.add(key)
            service = services.get(row.service_name.lower()) if row.service_name else None
            if row.service_name and service is None:
                not_found.add(row.service_name)
            new.append(replace(data, service_id=service.id if service else None))
        self.repository.bulk_create(new, self.user_id)
        return {'created': len(new), 'existing': duplicates, 'skipped': skipped,
                'services_not_found': sorted(not_found, key=str.lower),
                'services_created': services_created, 'specialties_created': specialties_created}
