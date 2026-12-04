"""API de sesiones clínicas y evolución (PB-ODO-004): AC-01..AC-12 del PLAN-2026-12-04."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal
from importlib import import_module
from threading import Barrier
from uuid import uuid4

from django.apps import apps as django_apps
from django.db import connections
from django.test import TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from modules.accounts.testing import make_admin
from modules.agenda.models import Appointment
from modules.customers.infrastructure.django.models import CustomerModel
from modules.dentistry.infrastructure.clinical_session_models import ClinicalSessionModel
from modules.dentistry.infrastructure.encounter_models import EncounterModel
from modules.dentistry.infrastructure.evaluation_models import EvaluationModel
from modules.dentistry.infrastructure.models import PatientModel
from modules.dentistry.infrastructure.proforma_models import DentalProformaLineModel
from modules.dentistry.infrastructure.treatment_plan_models import TreatmentItemClosureModel, TreatmentSessionModel
from modules.dentistry.tests.clinical_helpers import (
    ROOT, intervention, link_practitioner, register_session, save_draft, session_url,
)
from modules.modularity.infrastructure.django.repositories import DjangoCompanyModuleRepository
from modules.personnel.services import practitioner_for_user
from modules.receivables.infrastructure.django.models import ObligationModel, RenderedServiceModel
from modules.service_catalog.infrastructure.django.models import ServiceModel


class ClinicalSessionApiTests(TransactionTestCase):
    def setUp(self):
        self.admin = make_admin(username='session-admin')
        self.client = APIClient()
        self.client.force_authenticate(self.admin)
        modules = DjangoCompanyModuleRepository(self.admin.company_id)
        modules.enabled_keys()
        for key in ('catalog', 'services', 'dentistry'):
            modules.enable(key)
        company = self.admin.company_id
        self.customer = CustomerModel.objects.create(company_id=company, name='Rosa Pérez')
        PatientModel.objects.create(company_id=company, customer_id=self.customer.pk, created_by=self.admin.pk,
                                    updated_by=self.admin.pk)
        self.doctor = link_practitioner(self.admin, name='Dra. Paz')
        self.resina = ServiceModel.objects.create(company_id=company, name='Resina', base_price=Decimal('120.00'),
                                                  duration_minutes=30)
        self.evaluation = EvaluationModel.objects.create(
            company_id=company, customer_id=self.customer.pk, sequence=1, status='confirmed', dentition='permanent',
            clinical_date='2026-12-01', created_by=1, created_by_name='x')

    # --- ayudas ----------------------------------------------------------------------------------------------
    def plan(self, accept=(0, 1), sessions=3):
        """Plan confirmado (piezas 11 y 24) con proforma presentada y las líneas indicadas aceptadas."""
        items = [{'service_id': str(self.resina.pk), 'quantity': '1', 'piece': piece, 'surfaces': ['V'],
                  'planned_sessions': sessions} for piece in (11, 24)]
        plan = self.client.post(f'{ROOT}patients/{self.customer.pk}/treatment-plans/', {
            'date': '2026-12-01', 'professional_id': str(self.doctor.pk), 'items': items,
            'evaluation_id': str(self.evaluation.pk)}, format='json').json()
        self.client.post(f'{ROOT}treatment-plans/{plan["id"]}/confirm/')
        plan = self.client.post(f'{ROOT}treatment-plans/{plan["id"]}/generate-proforma/').json()
        proforma = plan['proforma']['id']
        self.assertEqual(self.client.post(f'{ROOT}proformas/{proforma}/present/').status_code, 200)
        if accept:
            lines = self.client.get(f'{ROOT}proformas/{proforma}/').json()['lines']
            response = self.client.post(f'{ROOT}proformas/{proforma}/decisions/', {
                'idempotency_key': str(uuid4()), 'decision': 'accepted', 'line_ids': [lines[p]['id'] for p in accept],
                'accepted_by_name': 'Rosa Pérez', 'medium': 'in_person'}, format='json')
            self.assertEqual(response.status_code, 201, response.content)
        return self.client.get(f'{ROOT}treatment-plans/{plan["id"]}/').json()

    def encounter(self, status='in_progress'):
        return EncounterModel.objects.create(
            company_id=self.admin.company_id, appointment_id=uuid4(), customer_id=self.customer.pk,
            professional_id=self.doctor.pk, status=status, started_at=timezone.now() - timedelta(minutes=10),
            started_by=1, started_by_name='x')

    def items(self, plan):
        return self.client.get(f'{ROOT}treatment-plans/{plan["id"]}/').json()['items']

    def money_snapshot(self):
        return (list(DentalProformaLineModel.objects.order_by('id').values_list('collected', flat=True)),
                ObligationModel.objects.count(), RenderedServiceModel.objects.count())

    def confirm(self, encounter, client=None):
        return (client or self.client).post(f'{session_url(encounter)}confirm/')

    # --- AC-01 / AC-08 ---------------------------------------------------------------------------------------
    def test_only_accepted_items_of_a_confirmed_plan_are_eligible(self):  # AC-01, AC-08
        plan = self.plan(accept=(0,))
        accepted, pending = plan['items']
        encounter = self.encounter()
        blocked = save_draft(self.client, encounter, [intervention(accepted['id']), intervention(pending['id'])])
        self.assertEqual((blocked.status_code, blocked.json()['code']), (409, 'item_not_eligible'))
        self.assertEqual(blocked.json()['items'], [
            {'item_id': pending['id'], 'reason': 'pending', 'proforma_id': plan['proforma']['id']}])
        self.assertFalse(ClinicalSessionModel.objects.exists())
        draft_plan = self.client.post(f'{ROOT}patients/{self.customer.pk}/treatment-plans/', {
            'date': '2026-12-01', 'professional_id': str(self.doctor.pk), 'evaluation_id': str(self.evaluation.pk),
            'items': [{'service_id': str(self.resina.pk), 'quantity': '1', 'piece': 16}]}, format='json').json()
        unconfirmed = save_draft(self.client, encounter, [intervention(draft_plan['items'][0]['id'])])
        self.assertEqual(unconfirmed.json()['items'][0]['reason'], 'plan_not_confirmed')
        missing = save_draft(self.client, encounter, [intervention(uuid4())])
        self.assertEqual(missing.json()['items'][0]['reason'], 'not_found')
        ok = save_draft(self.client, encounter, [intervention(accepted['id'], surfaces=['V', 'M'])])
        self.assertEqual(ok.status_code, 201, ok.content)
        self.assertEqual((ok.json()['status'], ok.json()['interventions'][0]['surfaces']), ('draft', ['M', 'V']))

    # --- AC-02 / AC-12 ---------------------------------------------------------------------------------------
    def test_first_confirmed_session_moves_item_in_progress_without_money(self):  # AC-02, AC-12
        plan = self.plan()
        item = plan['items'][0]
        before = self.money_snapshot()
        encounter = self.encounter()
        self.assertEqual(save_draft(self.client, encounter, [intervention(item['id'])]).status_code, 201)
        self.assertEqual(self.items(plan)[0]['clinical_status'], 'planned')  # el borrador no cuenta
        resaved = save_draft(self.client, encounter, [intervention(item['id'], notes='Nota corregida')])
        self.assertEqual(resaved.status_code, 200)
        listed = self.client.get(f'{ROOT}encounters/{encounter.pk}/treatment-items/').json()['items']
        self.assertEqual([(i['in_draft'], i['registered_here']) for i in listed], [(True, False), (False, False)])
        confirmed = self.confirm(encounter)
        self.assertEqual(confirmed.status_code, 200, confirmed.content)
        body = confirmed.json()
        self.assertTrue(body['created'])
        session = body['session']
        self.assertEqual((session['status'], session['professional']['name'], session['confirmed_by_name']),
                         ('confirmed', 'Dra. Paz', 'session-admin'))
        self.assertEqual(session['interventions'][0]['notes'], 'Nota corregida')
        self.assertEqual((self.items(plan)[0]['clinical_status'], self.items(plan)[0]['sessions_done']),
                         ('in_progress', 1))
        self.assertEqual(self.money_snapshot(), before)

    def test_executor_is_the_practitioner_of_the_confirming_user(self):  # AC-12
        item = self.plan()['items'][0]
        encounter = self.encounter()
        save_draft(self.client, encounter, [intervention(item['id'])])
        colleague = make_admin(company=self.admin.company, username='dr-luis')
        link_practitioner(colleague, name='Dr. Luis')
        other = APIClient()
        other.force_authenticate(colleague)
        session = self.confirm(encounter, other).json()['session']
        self.assertEqual((session['professional']['name'], session['created_by_name'], session['confirmed_by_name']),
                         ('Dr. Luis', 'session-admin', 'dr-luis'))

    # --- AC-03 -----------------------------------------------------------------------------------------------
    def test_only_linked_active_practitioners_with_specialty_can_write(self):  # AC-03
        item = self.plan()['items'][0]
        encounter = self.encounter()
        save_draft(self.client, encounter, [intervention(item['id'])])
        done = self.encounter()
        register_session(self.client, done, item['id'])
        confirmed = ClinicalSessionModel.objects.get(encounter=done)
        target = confirmed.interventions.get()
        amend_url = f'{ROOT}clinical-sessions/{confirmed.pk}/interventions/{target.pk}/amend/'
        variants = {'no_practitioner': {}, 'practitioner_inactive': {'active': False},
                    'no_specialty': {'specialty': False}}
        for reason, options in variants.items():
            user = make_admin(company=self.admin.company, username=f'user-{reason}')
            if reason != 'no_practitioner':
                link_practitioner(user, name=f'Prof {reason}', **options)
            client = APIClient()
            client.force_authenticate(user)
            view = client.get(session_url(encounter)).json()
            self.assertEqual((view['can_write'], view['write_block_reason']), (False, reason))
            calls = [save_draft(client, encounter, [intervention(item['id'])]),
                     client.delete(session_url(encounter)), self.confirm(encounter, client),
                     client.post(amend_url, {'reason': 'x', 'notes': 'y'}, format='json')]
            for response in calls:
                self.assertEqual((response.status_code, response.json()['code']), (403, 'not_practitioner'),
                                 (reason, response.content))
        self.assertEqual(ClinicalSessionModel.objects.get(encounter=encounter).status, 'draft')
        self.assertFalse(target.amendments.exists())
        mine = self.client.get(session_url(encounter)).json()
        self.assertEqual((mine['can_write'], mine['practitioner']['name']), (True, 'Dra. Paz'))

    def test_practitioner_facade(self):
        found = practitioner_for_user(self.admin.company_id, self.admin.pk)
        self.assertEqual((found['id'], found['active'], found['has_specialty']), (self.doctor.pk, True, True))
        self.assertIsNone(practitioner_for_user(uuid4(), self.admin.pk))  # otra empresa
        self.assertIsNone(practitioner_for_user(self.admin.company_id, None))

    # --- AC-04 / AC-07 ---------------------------------------------------------------------------------------
    def test_two_pieces_in_one_session_progress_independently(self):  # AC-04, AC-07
        plan = self.plan()
        piece11, piece24 = plan['items']
        first = self.encounter()
        response = save_draft(self.client, first, [
            intervention(piece11['id'], notes='Pieza 11', progress='continues'),
            intervention(piece24['id'], notes='Pieza 24')])
        self.assertEqual(response.status_code, 201, response.content)
        self.confirm(first)
        self.assertEqual([i['clinical_status'] for i in self.items(plan)], ['in_progress', 'in_progress'])
        second = self.encounter()
        save_draft(self.client, second, [intervention(piece11['id'], notes='Final 11', progress='completes'),
                                         intervention(piece24['id'], notes='Sigue 24')])
        self.confirm(second)
        items = self.items(plan)
        self.assertEqual([(i['clinical_status'], i['sessions_done']) for i in items],
                         [('completed', 2), ('in_progress', 2)])
        third = self.encounter()
        self.assertEqual(register_session(self.client, third, piece24['id']).status_code, 200)
        closed = save_draft(self.client, self.encounter(), [intervention(piece11['id'])])
        self.assertEqual(closed.json()['items'][0]['reason'], 'item_closed')
        notes = list(TreatmentSessionModel.objects.filter(encounter__in=[first, second]).order_by(
            'created_at', 'position').values_list('notes', flat=True))
        self.assertEqual(sorted(notes), ['Final 11', 'Pieza 11', 'Pieza 24', 'Sigue 24'])
        self.assertEqual(TreatmentItemClosureModel.objects.filter(kind='completed').count(), 1)

    # --- AC-05 -----------------------------------------------------------------------------------------------
    def test_amendment_keeps_original_and_shows_in_evolution(self):  # AC-05, AC-10
        item = self.plan()['items'][0]
        encounter = self.encounter()
        register_session(self.client, encounter, item['id'], notes='Original')
        session = ClinicalSessionModel.objects.get(encounter=encounter)
        target = session.interventions.get()
        url = f'{ROOT}clinical-sessions/{session.pk}/interventions/{target.pk}/amend/'
        self.assertEqual(self.client.post(url, {'notes': 'Nueva'}, format='json').status_code, 400)  # sin motivo
        self.assertEqual(self.client.post(url, {'reason': 'x', 'notes': 'Original'}, format='json').status_code, 400)
        amended = self.client.post(url, {'reason': 'Error de dictado', 'notes': 'Corregida'}, format='json')
        self.assertEqual(amended.status_code, 201, amended.content)
        target.refresh_from_db()
        self.assertEqual(target.notes, 'Original')
        evolution = self.client.get(f'{ROOT}patients/{self.customer.pk}/evolution/').json()
        entry = evolution['results'][0]['interventions'][0]
        self.assertEqual((entry['notes'], entry['original']['notes'], entry['amendments_count']),
                         ('Corregida', 'Original', 1))
        amendment = entry['amendments'][0]
        self.assertEqual((amendment['reason'], amendment['author_name'], amendment['before']['notes'],
                          amendment['after']['notes']), ('Error de dictado', 'session-admin', 'Original', 'Corregida'))
        EncounterModel.objects.filter(pk=encounter.pk).update(status='finished')
        later = self.client.post(url, {'reason': 'Otra', 'result': 'Bien'}, format='json')
        self.assertEqual(later.status_code, 201)  # la atención finalizada admite enmiendas
        self.assertEqual(self.client.post(f'{ROOT}clinical-sessions/{session.pk}/interventions/{uuid4()}/amend/',
                                          {'reason': 'x', 'notes': 'y'}, format='json').status_code, 404)

    # --- AC-06 -----------------------------------------------------------------------------------------------
    def test_retrying_confirmation_keeps_one_session(self):  # AC-06
        item = self.plan()['items'][0]
        before = self.money_snapshot()
        encounter = self.encounter()
        save_draft(self.client, encounter, [intervention(item['id'], progress='completes')])
        first, second = self.confirm(encounter), self.confirm(encounter)
        self.assertEqual((first.json()['created'], second.json()['created']), (True, False))
        self.assertEqual(first.json()['session']['id'], second.json()['session']['id'])
        self.assertEqual((ClinicalSessionModel.objects.count(), TreatmentSessionModel.objects.count(),
                          TreatmentItemClosureModel.objects.count()), (1, 1, 1))
        changed = save_draft(self.client, encounter, [intervention(item['id'])])
        self.assertEqual((changed.status_code, changed.json()['code']), (409, 'session_confirmed'))
        self.assertEqual(self.client.delete(session_url(encounter)).json()['code'], 'session_confirmed')
        self.assertEqual(self.money_snapshot(), before)

    def test_concurrent_confirmations_create_one_session(self):  # AC-06
        item = self.plan()['items'][0]
        encounter = self.encounter()
        save_draft(self.client, encounter, [intervention(item['id'], progress='completes')])
        barrier = Barrier(3)

        def run(_):
            try:
                barrier.wait()
                client = APIClient()
                client.force_authenticate(self.admin)
                response = self.confirm(encounter, client)
                return response.status_code, response.json()['created']
            finally:
                connections.close_all()

        with ThreadPoolExecutor(3) as pool:
            results = list(pool.map(run, range(3)))
        self.assertEqual(sorted(results), [(200, False), (200, False), (200, True)])
        self.assertEqual((TreatmentSessionModel.objects.count(), TreatmentItemClosureModel.objects.count()), (1, 1))

    # --- AC-09 -----------------------------------------------------------------------------------------------
    def test_finishing_an_encounter_with_a_draft_session_is_blocked(self):  # AC-09
        item = self.plan()['items'][0]
        modules = DjangoCompanyModuleRepository(self.admin.company_id)
        for key in ('personnel', 'agenda', 'customers'):
            modules.enable(key)
        starts = timezone.now() - timedelta(hours=1)
        appointment = Appointment.objects.create(
            company_id=self.admin.company_id, professional_id=self.doctor.pk, customer_id=self.customer.pk,
            customer_name=self.customer.name, service_id=uuid4(), service_name='Resina', starts=starts,
            ends=starts + timedelta(minutes=30), duration_minutes=30, status='confirmed', created_by=self.admin.pk)
        encounter_url = f'{ROOT}appointments/{appointment.pk}/encounter/'
        self.assertIn(self.client.post(f'{encounter_url}start/').status_code, (200, 201))
        encounter = EncounterModel.objects.get(appointment_id=appointment.pk)
        save_draft(self.client, encounter, [intervention(item['id'])])
        blocked = self.client.post(f'{encounter_url}finish/')
        self.assertEqual((blocked.status_code, blocked.json()['code']), (409, 'session_draft_pending'))
        encounter.refresh_from_db()
        self.assertEqual(encounter.status, 'in_progress')
        self.assertEqual(self.client.delete(session_url(encounter)).status_code, 204)
        done = self.client.post(f'{encounter_url}finish/')
        self.assertEqual(done.status_code, 200, done.content)
        encounter.refresh_from_db()
        self.assertEqual(encounter.status, 'finished')

    # --- casos borde entre guardar y confirmar --------------------------------------------------------------
    def test_item_closed_after_saving_blocks_confirmation_and_keeps_the_draft(self):  # Edge cases, AC-08
        plan = self.plan()
        item = plan['items'][0]
        encounter = self.encounter()
        self.assertEqual(save_draft(self.client, encounter, [intervention(item['id'], notes='Pieza 11')]).status_code,
                         201)
        # otra atención completa el mismo tratamiento mientras este borrador sigue abierto
        closed = register_session(self.client, self.encounter(), item['id'], progress='completes')
        self.assertEqual(closed.status_code, 200, closed.content)
        before = self.money_snapshot()
        blocked = self.confirm(encounter)
        self.assertEqual(blocked.status_code, 409)
        self.assertEqual(blocked.json()['items'],
                         [{'item_id': item['id'], 'reason': 'item_closed', 'proforma_id': None}])
        session = self.client.get(session_url(encounter)).json()['session']
        self.assertEqual((session['status'], session['interventions'][0]['notes']), ('draft', 'Pieza 11'))
        self.assertEqual(self.money_snapshot(), before)

    def test_archived_patient_cannot_save_or_confirm(self):  # Edge cases
        item = self.plan()['items'][0]
        encounter = self.encounter()
        save_draft(self.client, encounter, [intervention(item['id'])])
        PatientModel.objects.filter(customer_id=self.customer.pk).update(active=False)
        for response in (save_draft(self.client, encounter, [intervention(item['id'])]), self.confirm(encounter)):
            self.assertEqual((response.status_code, response.json()['code']), (409, 'patient_archived'))
        self.assertEqual(ClinicalSessionModel.objects.get().status, 'draft')

    def test_plan_revised_after_saving_resolves_by_lineage(self):  # Edge cases
        plan = self.plan()
        item = plan['items'][0]
        encounter = self.encounter()
        save_draft(self.client, encounter, [intervention(item['id'])])
        revision = self.client.post(f'{ROOT}treatment-plans/{plan["id"]}/revision/').json()
        self.assertEqual(self.confirm(encounter).status_code, 200)  # la revisión en borrador no cambia nada
        other = self.encounter()
        save_draft(self.client, other, [intervention(item['id'], progress='completes')])
        confirmed = self.client.post(f'{ROOT}treatment-plans/{revision["id"]}/confirm/')
        self.assertEqual(confirmed.json()['status'], 'confirmed', confirmed.content)
        done = self.confirm(other)
        self.assertEqual(done.status_code, 200, done.content)
        current = next(i for i in self.items(revision) if i['lineage_id'] == item['lineage_id'])
        self.assertEqual((current['clinical_status'], current['sessions_done']), ('completed', 2))  # sigue al linaje
        row = TreatmentSessionModel.objects.get(session__encounter_id=other.pk)
        self.assertEqual(str(row.lineage_id), item['lineage_id'])
        self.assertTrue(TreatmentItemClosureModel.objects.filter(lineage_id=item['lineage_id']).exists())

    # --- AC-10 -----------------------------------------------------------------------------------------------
    def test_evolution_is_chronological_paginated_and_without_drafts(self):  # AC-10
        item = self.plan(sessions=20)['items'][0]
        for minutes in (300, 200, 100):
            encounter = self.encounter()
            save_draft(self.client, encounter, [intervention(item['id'], notes=f'm{minutes}')],
                       attended_at=timezone.now() - timedelta(minutes=minutes))
            self.confirm(encounter)
        save_draft(self.client, self.encounter(), [intervention(item['id'], notes='borrador')])
        evolution = self.client.get(f'{ROOT}patients/{self.customer.pk}/evolution/?page_size=2').json()
        self.assertEqual((evolution['count'], evolution['can_write']), (3, True))
        self.assertEqual([s['interventions'][0]['notes'] for s in evolution['results']], ['m100', 'm200'])
        first = evolution['results'][0]
        self.assertEqual((first['professional']['name'], first['interventions'][0]['description'],
                          first['interventions'][0]['plan_number']), ('Dra. Paz', 'Resina', 'PT-000001'))
        self.assertIn('appointment_code', first)
        self.assertEqual(self.client.get(f'{ROOT}patients/{uuid4()}/evolution/').status_code, 404)

    # --- validaciones, aislamiento y estados ----------------------------------------------------------------
    def test_validation_state_and_isolation(self):
        item = self.plan()['items'][0]
        encounter = self.encounter()
        future = save_draft(self.client, encounter, [intervention(item['id'])],
                            attended_at=timezone.now() + timedelta(hours=2))
        self.assertIn('attended_at', future.json())
        bad = save_draft(self.client, encounter, [intervention(item['id'], surfaces=['O'])])
        self.assertEqual(bad.status_code, 400)
        empty = save_draft(self.client, encounter, [])
        self.assertEqual(empty.status_code, 201)
        self.assertEqual(self.confirm(encounter).status_code, 400)  # sin intervenciones
        finished = self.encounter(status='finished')
        self.assertEqual(save_draft(self.client, finished, [intervention(item['id'])]).json()['code'],
                         'encounter_finished')
        self.assertEqual(self.confirm(self.encounter()).status_code, 404)  # sin sesión
        stranger = make_admin(username='session-stranger')
        link_practitioner(stranger)
        modules = DjangoCompanyModuleRepository(stranger.company_id)
        modules.enabled_keys()
        for key in ('catalog', 'services', 'dentistry'):
            modules.enable(key)
        other = APIClient()
        other.force_authenticate(stranger)
        self.assertEqual(other.get(session_url(encounter)).status_code, 404)
        self.assertEqual(save_draft(other, encounter, [intervention(item['id'])]).status_code, 404)
        DjangoCompanyModuleRepository(self.admin.company_id).disable('dentistry')
        self.assertEqual(self.client.get(session_url(encounter)).status_code, 403)

    # --- AC-11 -----------------------------------------------------------------------------------------------
    def test_backfill_groups_existing_sessions_per_encounter(self):  # AC-11
        plan = self.plan()
        encounter = self.encounter()
        session = register_session(self.client, encounter, plan['items'][0]['id']).json()['session']
        ClinicalSessionModel.objects.filter(pk=session['id']).delete()  # la cascada borra su intervención
        table = TreatmentSessionModel._meta.db_table
        with connections['default'].cursor() as cursor:  # estado previo a 0014: filas sin sesión
            cursor.execute(f'ALTER TABLE {table} ALTER COLUMN session_id DROP NOT NULL')
        try:
            TreatmentSessionModel.objects.bulk_create([TreatmentSessionModel(
                company_id=self.admin.company_id, lineage_id=plan['items'][1]['lineage_id'],
                customer_id=self.customer.pk, encounter=encounter, performed_on='2026-12-01', notes='legado',
                created_by=5, created_by_name='Viejo')])
            backfill = import_module('modules.dentistry.migrations.0013_backfill_clinical_sessions').backfill
            backfill(django_apps, None)
            backfill(django_apps, None)  # repetible
        finally:
            with connections['default'].cursor() as cursor:
                cursor.execute(f'ALTER TABLE {table} ALTER COLUMN session_id SET NOT NULL')
        migrated = ClinicalSessionModel.objects.get()
        row = TreatmentSessionModel.objects.get()
        self.assertEqual((migrated.status, migrated.professional_id, migrated.confirmed_by_name),
                         ('confirmed', self.doctor.pk, 'Viejo'))
        self.assertEqual((row.session_id, row.piece, row.procedure), (migrated.pk, 24, 'Resina'))
        self.assertEqual(self.items(plan)[1]['clinical_status'], 'in_progress')
