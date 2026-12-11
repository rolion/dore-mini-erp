"""Casos de uso de la sesión clínica de una atención (PB-ODO-004).

Orden de bloqueos: atención → números de plan involucrados (ordenados) → sesión. Nada aquí escribe en la proforma,
en Cobros ni en Contabilidad (INV-09): completar un ítem solo crea su cierre clínico.
"""
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from modules.dentistry.application.treatment_plans import acceptance
from modules.dentistry.domain.clinical_session import (
    CONFIRMED, ClinicalSession, ClinicalSessionNotFound, ClinicalSessionStateError, Intervention, NotPractitioner,
    clean_surfaces, write_block_reason,
)
from modules.dentistry.domain.treatment_plan import CLOSURE_COMPLETED, CONFIRMED as PLAN_CONFIRMED, SUPERSEDED
from modules.dentistry.services import get_commitments

ZONE = ZoneInfo('America/La_Paz')


@dataclass(frozen=True)
class InterventionInput:
    item_id: UUID
    surfaces: tuple[str, ...] = ()
    procedure: str = ''
    notes: str = ''
    result: str = ''
    progress: str = 'continues'


@dataclass(frozen=True)
class SessionInput:
    attended_at: datetime
    interventions: list[InterventionInput]


class ClinicalSessionService:
    def __init__(self, repository, plans, encounters, patients, practitioners, professionals, agenda, *,
                 user_id=None, user_name='', clock=None):
        self.repository, self.plans, self.encounters = repository, plans, encounters
        self.patients, self.practitioners, self.professionals, self.agenda = (
            patients, practitioners, professionals, agenda)
        self.user_id, self.user_name = user_id, user_name
        self.clock = clock or (lambda: datetime.now(ZONE))
        self.company_id = repository.company_id

    # --- permiso ------------------------------------------------------------------------------------------
    def practitioner(self) -> dict | None:
        return self.practitioners.for_user(self.user_id)

    def require_practitioner(self) -> dict:
        found = self.practitioner()
        reason = write_block_reason(found)
        if reason:
            raise NotPractitioner(reason)
        return found

    # --- lectura ------------------------------------------------------------------------------------------
    def view(self, encounter_id: UUID) -> dict:
        encounter = self.encounters.get(encounter_id)
        session = self.repository.for_encounter(encounter.id)
        found = self.practitioner()
        reason = write_block_reason(found)
        return {'session': self.serialize([session])[0] if session else None,
                'can_write': reason is None, 'write_block_reason': reason,
                'practitioner': {'id': str(found['id']), 'name': found['name']} if found else None,
                'encounter_status': encounter.status}

    def serialize(self, sessions, *, with_amendments: bool = False, appointments: bool = False) -> list[dict]:
        lineages = {i.lineage_id for s in sessions for i in s.interventions}
        items = self.plans.items_by_lineage(lineages) if lineages else {}
        names = self.professionals.names({s.professional_id for s in sessions if s.professional_id})
        codes = {}
        if appointments and sessions:
            codes = {k: v.code for k, v in self.agenda.get_many({s.appointment_id for s in sessions}).items()}
        result = []
        for s in sessions:
            rows = []
            for i in s.interventions:
                item = items.get(i.lineage_id)
                current = s.current(i)
                own = [a for a in s.amendments if a.intervention_id == i.id]
                row = {'id': str(i.id), 'item_id': str(i.item_id) if i.item_id else None,
                       'lineage_id': str(i.lineage_id), 'piece': i.piece, 'surfaces': list(current['surfaces']),
                       'procedure': current['procedure'], 'notes': current['notes'], 'result': current['result'],
                       'progress': i.progress, 'amendments_count': len(own),
                       'description': item.description if item else '',
                       'plan_id': str(item.plan_id) if item else None,
                       'plan_number': item.plan.number if item else ''}
                if with_amendments:
                    row['original'] = {**i.content(), 'surfaces': list(i.surfaces)}
                    row['amendments'] = [{
                        'id': str(a.id), 'reason': a.reason, 'author_name': a.author_name,
                        'created_at': a.created_at.isoformat(),
                        'before': {**a.before, 'surfaces': list(a.before.get('surfaces', ''))},
                        'after': {**a.after, 'surfaces': list(a.after.get('surfaces', ''))}} for a in own]
                rows.append(row)
            entry = {'id': str(s.id), 'encounter_id': str(s.encounter_id), 'appointment_id': str(s.appointment_id),
                     'status': s.status, 'attended_at': s.attended_at.astimezone(ZONE).isoformat(),
                     'professional': ({'id': str(s.professional_id), 'name': names.get(s.professional_id, '')}
                                      if s.professional_id else None),
                     'created_by_name': s.created_by_name,
                     'created_at': s.created_at.isoformat() if s.created_at else None,
                     'confirmed_by_name': s.confirmed_by_name,
                     'confirmed_at': s.confirmed_at.isoformat() if s.confirmed_at else None,
                     'interventions': rows}
            if appointments:
                entry['appointment_code'] = codes.get(s.appointment_id)
            result.append(entry)
        return result

    def evolution_rows(self, customer_id: UUID):
        """Sesiones confirmadas del paciente, más recientes primero (la vista pagina y luego serializa)."""
        self.patients.patients.get(customer_id)  # 404 si no es de la empresa
        return self.repository.confirmed_for_patient(customer_id)

    # --- escritura ----------------------------------------------------------------------------------------
    def save_draft(self, encounter_id: UUID, data: SessionInput) -> tuple[ClinicalSession, bool]:
        self.require_practitioner()
        encounter = self._encounter_in_progress(encounter_id)
        existing = self.repository.for_encounter(encounter.id)
        if existing is not None and existing.status == CONFIRMED:
            raise ClinicalSessionStateError('La sesión ya está confirmada; solo admite enmiendas.',
                                            'session_confirmed')
        resolved = self._eligible(encounter, [i.item_id for i in data.interventions])
        session = self.repository.for_encounter(encounter.id, for_update=True)
        if session is None:
            session = ClinicalSession.new(
                encounter_id=encounter.id, appointment_id=encounter.appointment_id, customer_id=encounter.customer_id,
                attended_at=data.attended_at, created_by=self.user_id, created_by_name=self.user_name)
        interventions = []
        for entry in data.interventions:
            _, item = resolved[entry.item_id]
            interventions.append(Intervention.new(
                item_id=item.id, lineage_id=item.lineage_id, piece=item.piece,
                surfaces=clean_surfaces(item.piece, entry.surfaces), procedure=(entry.procedure or '').strip(),
                notes=(entry.notes or '').strip(), result=(entry.result or '').strip(), progress=entry.progress))
        session.replace_draft(attended_at=data.attended_at, interventions=interventions,
                              earliest=encounter.started_at, now=self.clock())
        created = self.repository.save_draft(session, self._day(session))
        return self.repository.for_encounter(encounter.id), created

    def discard(self, encounter_id: UUID) -> None:
        self.require_practitioner()
        encounter = self.encounters.get(encounter_id, locked=True)
        session = self.repository.for_encounter(encounter.id, for_update=True)
        if session is None:
            raise ClinicalSessionNotFound()
        if session.status == CONFIRMED:
            raise ClinicalSessionStateError('Una sesión confirmada no se descarta.', 'session_confirmed')
        self._ensure_in_progress(encounter)
        self.repository.delete_draft(session)

    def confirm(self, encounter_id: UUID) -> tuple[ClinicalSession, bool]:
        practitioner = self.require_practitioner()
        encounter = self.encounters.get(encounter_id, locked=True)
        session = self.repository.for_encounter(encounter.id)
        if session is None:
            raise ClinicalSessionNotFound()
        if session.status == CONFIRMED:
            return session, False  # reintento: sin filas ni cierres nuevos
        self._ensure_in_progress(encounter)
        resolved = self._eligible(encounter, [i.item_id for i in session.interventions])
        session = self.repository.for_encounter(encounter.id, for_update=True)
        if session.status == CONFIRMED:
            return session, False
        session.confirm(professional_id=practitioner['id'], user_id=self.user_id, user_name=self.user_name,
                        now=self.clock())
        self.repository.save_confirmation(session, self._day(session))
        for intervention in session.completing():
            _, item = resolved[intervention.item_id]
            if not self.plans.closures([item.lineage_id]):
                self.plans.add_closure(lineage_id=item.lineage_id, kind=CLOSURE_COMPLETED, reason='',
                                       created_by=self.user_id, created_by_name=self.user_name)
        return self.repository.for_encounter(encounter.id), True

    def amend(self, session_id: UUID, intervention_id: UUID, changes: dict, reason) -> ClinicalSession:
        self.require_practitioner()
        session = self.repository.get(session_id, for_update=True)
        if session is None:
            raise ClinicalSessionNotFound()
        intervention = session.intervention(intervention_id)
        if 'surfaces' in changes:
            changes = {**changes, 'surfaces': clean_surfaces(intervention.piece, changes['surfaces'])}
        for key in ('procedure', 'notes', 'result'):
            if key in changes:
                changes[key] = (changes[key] or '').strip()
        amendment = session.amend(intervention_id, changes, reason, author_id=self.user_id,
                                  author_name=self.user_name, now=self.clock())
        self.repository.add_amendment(amendment)
        return self.repository.get(session_id)

    # --- apoyo --------------------------------------------------------------------------------------------
    @staticmethod
    def _day(session: ClinicalSession):
        return session.attended_at.astimezone(ZONE).date()

    @staticmethod
    def _ensure_in_progress(encounter) -> None:
        if encounter.status != 'in_progress':
            raise ClinicalSessionStateError('La atención no está en progreso.', f'encounter_{encounter.status}')

    def _encounter_in_progress(self, encounter_id: UUID):
        encounter = self.encounters.get(encounter_id, locked=True)
        self._ensure_in_progress(encounter)
        return encounter

    def _eligible(self, encounter, item_ids) -> dict:
        """`{item_id: (plan, ítem vigente)}` si todos son elegibles (INV-04); si no, 409 con el motivo de cada uno.

        Un ítem de una versión reemplazada se resuelve por linaje en la versión confirmada vigente.
        """
        self.patients.require_active(encounter.customer_id)
        found: dict = {}
        for item_id in item_ids:
            pair = self.plans.item_plan(item_id)
            found[item_id] = pair if pair and pair[0].customer_id == encounter.customer_id else None
        for number in sorted({pair[0].number for pair in found.values() if pair}):
            self.plans.lock_number(number)
        snapshots_needed: dict = {}
        resolved: dict = {}
        problems: list[dict] = []
        for item_id, pair in found.items():
            if pair is None:
                problems.append({'item_id': str(item_id), 'reason': 'not_found', 'proforma_id': None})
                continue
            plan, item = pair
            plan = self.plans.get(plan.id)
            if plan.status == SUPERSEDED:
                current = self.plans.confirmed_item_by_lineage(plan.number, item.lineage_id)
                if current is not None:
                    plan, item = current
            if plan.status != PLAN_CONFIRMED:
                problems.append({'item_id': str(item_id), 'reason': 'plan_not_confirmed', 'proforma_id': None})
                continue
            resolved[item_id] = (plan, item)
            if plan.proforma_number:
                snapshots_needed[plan.proforma_number] = None
        snapshots = get_commitments(self.company_id, set(snapshots_needed)) if snapshots_needed else {}
        closures = self.plans.closures([item.lineage_id for _, item in resolved.values()])
        for item_id, (plan, item) in list(resolved.items()):
            if item.lineage_id in closures:
                problems.append({'item_id': str(item_id), 'reason': 'item_closed', 'proforma_id': None})
                continue
            verdict = acceptance(item, snapshots.get(plan.proforma_number))
            if verdict['state'] != 'accepted':
                problems.append({'item_id': str(item_id), 'reason': verdict['reason'],
                                 'proforma_id': verdict['proforma_id']})
        if problems:
            raise ClinicalSessionStateError('Hay tratamientos que no se pueden registrar en esta sesión.',
                                            'item_not_eligible', {'items': problems})
        return resolved
