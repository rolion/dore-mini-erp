from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier
from uuid import uuid4

from django.db import connections
from django.test import TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from modules.accounts.testing import make_admin
from modules.customers.infrastructure.django.models import CustomerModel
from modules.dentistry.infrastructure.encounter_models import EncounterModel
from modules.dentistry.infrastructure.evaluation_models import EvaluationModel
from modules.dentistry.infrastructure.models import PatientModel
from modules.dentistry.infrastructure.proforma_models import DentalProformaLineModel, DentalProformaModel
from modules.dentistry.infrastructure.treatment_plan_models import TreatmentSessionModel
from modules.modularity.infrastructure.django.repositories import DjangoCompanyModuleRepository
from modules.personnel.infrastructure.django.models import ProfessionalModel
from modules.service_catalog.infrastructure.django.models import ServiceModel

ROOT = '/api/dentistry/'


class TreatmentPlanApiTests(TransactionTestCase):
    def setUp(self):
        self.admin = make_admin(username='plan-admin')
        self.other = make_admin(username='plan-other')
        self.client = APIClient()
        self.client.force_authenticate(self.admin)
        self.modules = DjangoCompanyModuleRepository(self.admin.company_id)
        self.modules.enabled_keys()
        for key in ('catalog', 'services', 'dentistry'):
            self.modules.enable(key)
        company = self.admin.company_id
        self.customer = CustomerModel.objects.create(company_id=company, name='Rosa Pérez')
        self.patient = PatientModel.objects.create(
            company_id=company, customer_id=self.customer.pk, created_by=self.admin.pk, updated_by=self.admin.pk)
        self.doctor = ProfessionalModel.objects.create(company_id=company, name='Dra. Paz', created_by=1, updated_by=1)
        self.resina = ServiceModel.objects.create(company_id=company, name='Resina', base_price=Decimal('120.00'),
                                                  duration_minutes=30)
        self.endo = ServiceModel.objects.create(company_id=company, name='Endodoncia', base_price=Decimal('500.00'),
                                                duration_minutes=60)
        self.consulta = ServiceModel.objects.create(company_id=company, name='Control', base_price=Decimal('30.00'),
                                                    duration_minutes=15)
        self.evaluation = EvaluationModel.objects.create(
            company_id=company, customer_id=self.customer.pk, sequence=1, status='confirmed', dentition='permanent',
            clinical_date='2026-12-01', created_by=1, created_by_name='x')
        self.url = f'{ROOT}patients/{self.customer.pk}/treatment-plans/'

    # --- ayudas ----------------------------------------------------------------------------------------------
    def body(self, items=None, **extra):
        items = items if items is not None else [
            {'service_id': str(self.resina.pk), 'quantity': '1', 'piece': 16, 'surfaces': ['O', 'D'], 'phase': 1},
            {'service_id': str(self.endo.pk), 'quantity': '1', 'piece': 26, 'phase': 2, 'planned_sessions': 3}]
        return {'date': '2026-12-01', 'professional_id': str(self.doctor.pk), 'items': items,
                'evaluation_id': str(self.evaluation.pk), **extra}

    def create(self, **kwargs):
        return self.client.post(self.url, self.body(**kwargs), format='json')

    def plan_url(self, plan, suffix=''):
        return f'{ROOT}treatment-plans/{plan["id"]}/{suffix}'

    def confirmed(self, **kwargs):
        plan = self.create(**kwargs).json()
        return self.client.post(self.plan_url(plan, 'confirm/')).json()

    def with_proforma(self, accept=(0,), **kwargs):
        """Plan confirmado con proforma presentada y las líneas indicadas (por posición) aceptadas."""
        plan = self.confirmed(**kwargs)
        plan = self.client.post(self.plan_url(plan, 'generate-proforma/')).json()
        proforma = plan['proforma']
        self.assertEqual(self.client.post(f'{ROOT}proformas/{proforma["id"]}/present/').status_code, 200)
        self.decide(proforma['id'], accept)
        return self.client.get(self.plan_url(plan)).json()

    def decide(self, proforma_id, positions, decision='accepted'):
        lines = self.client.get(f'{ROOT}proformas/{proforma_id}/').json()['lines']
        data = {'idempotency_key': str(uuid4()), 'decision': decision,
                'line_ids': [lines[p]['id'] for p in positions]}
        if decision == 'accepted':
            data.update({'accepted_by_name': 'Rosa Pérez', 'medium': 'in_person'})
        response = self.client.post(f'{ROOT}proformas/{proforma_id}/decisions/', data, format='json')
        self.assertEqual(response.status_code, 201, response.content)

    def encounter(self, status='in_progress', customer=None):
        return EncounterModel.objects.create(
            company_id=self.admin.company_id, appointment_id=uuid4(), customer_id=(customer or self.customer).pk,
            professional_id=self.doctor.pk, status=status, started_at=timezone.now(), started_by=1,
            started_by_name='x')

    def session(self, encounter, item, **extra):
        return self.client.post(f'{ROOT}encounters/{encounter.pk}/sessions/',
                                {'item_id': item['id'], **extra}, format='json')

    @staticmethod
    def as_input(items):
        return [{'id': i['id'], 'service_id': i['service_id'], 'quantity': i['quantity'], 'piece': i['piece'],
                 'surfaces': i['surfaces'], 'phase': i['phase'], 'planned_sessions': i['planned_sessions'],
                 'observations': i['observations']} for i in items]

    # --- AC-01 / AC-02 ----------------------------------------------------------------------------------------
    def test_create_draft_with_piece_surfaces_and_general_service(self):  # AC-01
        response = self.create(items=[
            {'service_id': str(self.resina.pk), 'quantity': '1', 'piece': 16, 'surfaces': ['D', 'O'], 'phase': 1},
            {'service_id': str(self.consulta.pk), 'quantity': '1', 'phase': 1}], customer_id=str(uuid4()))
        self.assertEqual(response.status_code, 201, response.content)
        body = response.json()
        self.assertEqual((body['number'], body['version'], body['status'], body['patient_name']),
                         ('PT-000001', 1, 'draft', 'Rosa Pérez'))
        self.assertEqual(body['customer_id'], str(self.customer.pk))
        first, general = body['items']
        self.assertEqual((first['piece_label'], first['description'], first['unit_price']),
                         ('16-DO', 'Resina', '120.00'))
        self.assertEqual((general['piece'], general['piece_label']), (None, ''))
        self.assertEqual(body['allowed_actions'], ['edit', 'confirm', 'cancel'])

    def test_invalid_data_is_rejected_per_field(self):  # AC-01
        bad = self.create(items=[
            {'service_id': str(self.resina.pk), 'quantity': '1', 'piece': 99},
            {'service_id': str(self.resina.pk), 'quantity': '1', 'piece': 11, 'surfaces': ['O']},
            {'service_id': str(uuid4()), 'quantity': '1'},
            {'service_id': str(self.resina.pk), 'quantity': '1', 'phase': 0}])
        self.assertEqual(bad.status_code, 400, bad.content)
        errors = bad.json()['items']
        self.assertIn('surfaces', errors[1])
        self.assertIn('service_id', errors[2])
        piece_and_phase = self.create(items=[
            {'service_id': str(self.resina.pk), 'quantity': '1', 'piece': 99},
            {'service_id': str(self.resina.pk), 'quantity': '1', 'phase': 0}])
        self.assertIn('piece', piece_and_phase.json()['items'][0])
        self.assertIn('phase', piece_and_phase.json()['items'][1])
        foreign = ProfessionalModel.objects.create(company_id=uuid4(), name='Ajeno', created_by=1, updated_by=1)
        for professional in (str(foreign.pk), str(uuid4()), None):
            response = self.create(professional_id=professional)
            self.assertEqual((response.status_code, 'professional_id' in response.json()), (400, True))
        self.assertEqual(self.create(evaluation_id=str(uuid4())).status_code, 400)

    def test_edit_only_draft_then_confirm(self):  # AC-02
        plan = self.create().json()
        items = self.as_input(plan['items'])
        items[0]['quantity'] = '2.00'
        body = self.body(items=items)
        updated = self.client.put(self.plan_url(plan), body, format='json')
        self.assertEqual((updated.status_code, updated.json()['items'][0]['quantity']), (200, '2.00'))
        self.assertEqual(updated.json()['items'][0]['id'], plan['items'][0]['id'])
        confirmed = self.client.post(self.plan_url(plan, 'confirm/'))
        self.assertEqual((confirmed.status_code, confirmed.json()['status']), (200, 'confirmed'))
        self.assertEqual(self.client.put(self.plan_url(plan), body, format='json').status_code, 409)
        self.assertEqual(self.client.post(self.plan_url(plan, 'confirm/')).status_code, 409)

    def test_confirm_needs_items_and_active_patient(self):  # INV-02
        empty = self.create(items=[]).json()
        self.assertEqual(self.client.post(self.plan_url(empty, 'confirm/')).status_code, 400)
        plan = self.create().json()
        self.patient.active = False
        self.patient.save()
        self.assertEqual(self.client.post(self.plan_url(plan, 'confirm/')).status_code, 409)
        self.assertEqual(self.create().status_code, 409)

    def test_list_filters_and_shows_one_row_per_number(self):
        first = self.confirmed()
        self.client.post(self.plan_url(first, 'revision/'))
        self.create()
        everything = self.client.get(f'{ROOT}treatment-plans/').json()
        self.assertEqual(everything['count'], 2)
        self.assertEqual({(r['number'], r['version']) for r in everything['results']},
                         {('PT-000001', 2), ('PT-000002', 1)})
        drafts = self.client.get(f'{ROOT}treatment-plans/', {'status': 'draft', 'q': 'rosa'}).json()
        self.assertEqual(drafts['count'], 2)
        self.assertEqual(self.client.get(f'{ROOT}treatment-plans/', {'status': 'x'}).status_code, 400)
        self.assertEqual(self.client.get(f'{ROOT}treatment-plans/', {'patient': 'x'}).status_code, 400)
        self.assertEqual(self.client.get(self.url).json()['count'], 2)

    # --- AC-03 / AC-04 ---------------------------------------------------------------------------------------
    def test_generate_proforma_one_line_per_item_and_is_idempotent(self):  # AC-03
        plan = self.confirmed()
        self.assertIn('generate-proforma', plan['allowed_actions'])
        generated = self.client.post(self.plan_url(plan, 'generate-proforma/'))
        self.assertEqual(generated.status_code, 201, generated.content)
        body = generated.json()
        proforma = DentalProformaModel.objects.get(number=body['proforma']['number'])
        lines = list(DentalProformaLineModel.objects.filter(proforma=proforma).order_by('position'))
        self.assertEqual([(l.description, l.dental_piece, l.quantity, l.unit_price) for l in lines],
                         [('Resina', '16-DO', Decimal('1.00'), Decimal('120.00')),
                          ('Endodoncia', '26', Decimal('1.00'), Decimal('500.00'))])
        self.assertEqual((proforma.status, proforma.customer_id, proforma.professional_id),
                         ('draft', self.customer.pk, self.doctor.pk))
        self.assertNotIn('generate-proforma', body['allowed_actions'])
        again = self.client.post(self.plan_url(plan, 'generate-proforma/'))
        self.assertEqual((again.status_code, again.json()['code']), (409, 'nothing_to_generate'))
        self.assertEqual(DentalProformaLineModel.objects.count(), 2)
        self.assertEqual(self.client.post(self.plan_url(self.create().json(), 'generate-proforma/')).status_code, 409)

    def test_detail_shows_acceptance_progress_and_payment_separately(self):  # AC-04
        plan = self.with_proforma(accept=(0,))
        first, second = plan['items']
        self.assertEqual(first['acceptance']['state'], 'accepted')
        self.assertEqual((second['acceptance']['state'], second['acceptance']['reason']), ('pending', 'pending'))
        self.assertEqual((first['clinical_status'], first['payment']['collected']), ('planned', False))
        self.assertEqual(first['acceptance']['proforma_id'], plan['proforma']['id'])

    # --- AC-05 / AC-06 ---------------------------------------------------------------------------------------
    def test_only_the_accepted_item_can_be_executed(self):  # AC-05
        plan = self.with_proforma(accept=(0,))
        accepted, pending = plan['items']
        encounter = self.encounter()
        self.assertEqual(self.session(encounter, accepted).status_code, 201)
        blocked = self.session(encounter, pending)
        self.assertEqual((blocked.status_code, blocked.json()['code'], blocked.json()['reason']),
                         (409, 'item_not_accepted', 'pending'))
        self.assertEqual(blocked.json()['proforma_id'], plan['proforma']['id'])
        self.assertEqual(TreatmentSessionModel.objects.count(), 1)

    def test_rejected_and_unlinked_items_are_blocked_with_reason(self):  # AC-05
        plan = self.with_proforma(accept=(0,))
        self.decide(plan['proforma']['id'], [1], 'rejected')
        rejected = self.client.get(self.plan_url(plan)).json()['items'][1]
        self.assertEqual(rejected['acceptance']['reason'], 'rejected')
        self.assertEqual(self.session(self.encounter(), rejected).json()['reason'], 'rejected')
        unlinked = self.confirmed()['items'][0]
        blocked = self.session(self.encounter(), unlinked)
        self.assertEqual((blocked.json()['code'], blocked.json()['reason']), ('item_not_accepted', 'no_proforma'))

    def test_three_sessions_keep_a_single_item_until_explicit_completion(self):  # AC-06
        plan = self.with_proforma(accept=(0, 1))
        item = plan['items'][1]
        self.assertEqual(item['planned_sessions'], 3)
        for index in range(3):
            response = self.session(self.encounter(), item, notes=f'Sesión {index}')
            self.assertEqual(response.status_code, 201, response.content)
            detail = self.client.get(self.plan_url(plan)).json()
            self.assertEqual(len(detail['items']), 2)
            self.assertEqual((detail['items'][1]['sessions_done'], detail['items'][1]['clinical_status']),
                             (index + 1, 'in_progress'))
        self.assertIn('complete', detail['items'][1]['allowed_actions'])
        done = self.client.post(self.plan_url(plan, f'items/{item["id"]}/complete/')).json()
        self.assertEqual((done['items'][1]['clinical_status'], done['items'][1]['sessions_done']), ('completed', 3))
        self.assertEqual(self.client.post(self.plan_url(plan, f'items/{item["id"]}/complete/')).status_code, 409)
        self.assertEqual(self.session(self.encounter(), item).json()['code'], 'item_closed')

    def test_repeating_a_session_in_the_same_encounter_is_idempotent(self):  # AC-06
        item = self.with_proforma()['items'][0]
        encounter = self.encounter()
        first, second = self.session(encounter, item), self.session(encounter, item, notes='otra')
        self.assertEqual((first.status_code, second.status_code), (201, 200))
        self.assertEqual(first.json()['id'], second.json()['id'])
        self.assertEqual(TreatmentSessionModel.objects.count(), 1)

    def test_cannot_complete_without_sessions_and_session_rules(self):  # INV-07/08
        plan = self.with_proforma(accept=(0,))
        item = plan['items'][0]
        none = self.client.post(self.plan_url(plan, f'items/{item["id"]}/complete/'))
        self.assertEqual((none.status_code, none.json()['code']), (409, 'no_sessions'))
        finished = self.encounter(status='finished')
        self.assertEqual(self.session(finished, item).json()['code'], 'encounter_finished')
        stranger = CustomerModel.objects.create(company_id=self.admin.company_id, name='Otro')
        self.assertEqual(self.session(self.encounter(customer=stranger), item).status_code, 404)
        self.assertEqual(self.client.post(f'{ROOT}encounters/{uuid4()}/sessions/', {'item_id': item['id']},
                                          format='json').status_code, 404)
        self.assertEqual(self.client.post(f'{ROOT}encounters/{finished.pk}/sessions/', {}, format='json')
                         .status_code, 400)

    def test_encounter_lists_open_items_with_their_acceptance(self):  # UI-04
        plan = self.with_proforma(accept=(0,))
        encounter = self.encounter()
        self.session(encounter, plan['items'][0])
        items = self.client.get(f'{ROOT}encounters/{encounter.pk}/treatment-items/').json()['items']
        self.assertEqual([(i['description'], i['acceptance']['state'], i['registered_here'], i['sessions_done'])
                          for i in items], [('Resina', 'accepted', True, 1), ('Endodoncia', 'pending', False, 0)])
        self.client.post(self.plan_url(plan, f'items/{plan["items"][1]["id"]}/cancel/'), {'reason': 'x'},
                         format='json')
        again = self.client.get(f'{ROOT}encounters/{encounter.pk}/treatment-items/').json()['items']
        self.assertEqual([i['description'] for i in again], ['Resina'])

    # --- AC-07 -----------------------------------------------------------------------------------------------
    def test_revision_keeps_original_version_and_historical_proforma(self):  # AC-07
        plan = self.with_proforma(accept=(0, 1))
        original_item = plan['items'][0]
        self.session(self.encounter(), original_item)
        revision = self.client.post(self.plan_url(plan, 'revision/'))
        self.assertEqual((revision.status_code, revision.json()['version'], revision.json()['status']),
                         (201, 2, 'draft'))
        draft = revision.json()
        self.assertTrue(all(i['inherited'] for i in draft['items']))
        self.assertEqual(self.client.post(self.plan_url(plan, 'revision/')).status_code, 409)
        extra = {'service_id': str(self.consulta.pk), 'quantity': '1', 'phase': 3}
        inherited = self.as_input(draft['items'])
        removed = self.client.put(self.plan_url(draft), self.body(items=inherited[:1] + [extra]), format='json')
        self.assertEqual(removed.status_code, 409)  # quitó un ítem heredado
        saved = self.client.put(self.plan_url(draft), self.body(items=inherited + [extra]), format='json')
        self.assertEqual(saved.status_code, 200, saved.content)
        confirmed = self.client.post(self.plan_url(draft, 'confirm/')).json()
        self.assertEqual(confirmed['status'], 'confirmed')
        self.assertEqual([v['status'] for v in confirmed['versions']], ['superseded', 'confirmed'])
        old = self.client.get(self.plan_url(plan)).json()
        self.assertEqual((old['status'], len(old['items'])), ('superseded', 2))
        self.assertEqual(self.session(self.encounter(), original_item).json()['code'], 'plan_not_confirmed')
        carried = confirmed['items'][0]  # el avance sigue el linaje, no la versión
        self.assertEqual((carried['sessions_done'], carried['acceptance']['state']), (1, 'accepted'))
        regenerated = self.client.post(self.plan_url(confirmed, 'generate-proforma/'))
        self.assertEqual(regenerated.status_code, 201, regenerated.content)
        versions = list(DentalProformaModel.objects.filter(number=plan['proforma']['number']).order_by('version'))
        self.assertEqual([(v.version, v.status) for v in versions], [(1, 'presented'), (2, 'draft')])
        self.assertEqual((versions[0].lines.count(), versions[1].lines.count()), (2, 3))  # la histórica no cambia
        after = self.client.get(self.plan_url(confirmed)).json()['items']
        self.assertEqual(after[0]['acceptance']['state'], 'accepted')  # la versión 1 sigue vigente hasta presentar
        self.assertEqual(after[2]['acceptance']['state'], 'pending')

    # --- AC-08 -----------------------------------------------------------------------------------------------
    def test_cancelling_keeps_sessions_and_does_not_touch_proforma(self):  # AC-08
        plan = self.with_proforma(accept=(0,))
        item = plan['items'][0]
        self.session(self.encounter(), item)
        needs_reason = self.client.post(self.plan_url(plan, f'items/{item["id"]}/cancel/'), {}, format='json')
        self.assertEqual(needs_reason.status_code, 400)
        cancelled = self.client.post(self.plan_url(plan, f'items/{item["id"]}/cancel/'), {'reason': 'Desiste'},
                                     format='json').json()
        self.assertEqual((cancelled['items'][0]['clinical_status'], cancelled['items'][0]['sessions_done']),
                         ('cancelled', 1))
        whole = self.client.post(self.plan_url(plan, 'cancel/'), {'reason': 'Se mudó'}, format='json').json()
        self.assertEqual((whole['status'], whole['cancellation_reason']), ('cancelled', 'Se mudó'))
        self.assertEqual({i['clinical_status'] for i in whole['items']}, {'cancelled'})
        self.assertEqual(whole['items'][0]['sessions_done'], 1)
        proforma = DentalProformaModel.objects.get(number=plan['proforma']['number'])
        self.assertEqual((proforma.status, proforma.lines.count()), ('presented', 2))
        self.assertEqual(self.client.post(self.plan_url(plan, 'cancel/'), {'reason': 'x'},
                                          format='json').status_code, 409)

    def test_cancelling_a_draft_revision_leaves_the_confirmed_plan(self):
        plan = self.confirmed()
        draft = self.client.post(self.plan_url(plan, 'revision/')).json()
        blocked = self.client.post(self.plan_url(plan, 'cancel/'), {'reason': 'x'}, format='json')
        self.assertEqual(blocked.json()['code'], 'revision_open')
        self.assertEqual(self.client.post(self.plan_url(draft, 'cancel/'), {'reason': 'x'},
                                          format='json').status_code, 200)
        self.assertEqual(self.client.get(self.plan_url(plan)).json()['status'], 'confirmed')

    # --- AC-09 -----------------------------------------------------------------------------------------------
    def test_isolation_permissions_and_modules(self):  # AC-09
        plan = self.with_proforma()
        stranger = APIClient()
        stranger.force_authenticate(self.other)
        self.assertEqual(stranger.get(self.plan_url(plan)).status_code, 403)  # sin módulos
        modules = DjangoCompanyModuleRepository(self.other.company_id)
        modules.enabled_keys()
        for key in ('catalog', 'services', 'dentistry'):
            modules.enable(key)
        self.assertEqual(stranger.get(self.plan_url(plan)).status_code, 404)
        self.assertEqual(stranger.post(self.plan_url(plan, 'confirm/')).status_code, 404)
        self.assertEqual(stranger.get(self.url).status_code, 404)
        self.assertEqual(stranger.get(f'{ROOT}treatment-plans/').json()['count'], 0)
        self.assertEqual(stranger.get(f'{ROOT}encounters/{self.encounter().pk}/treatment-items/').status_code, 404)
        self.modules.disable('services')
        response = self.client.get(self.plan_url(plan))
        self.assertEqual((response.status_code, response.json()['code']), (403, 'module_disabled'))
        self.assertIn(APIClient().get(f'{ROOT}treatment-plans/').status_code, (401, 403))

    # --- AC-10 ----------------------------------------------------------------------------------------------
    def test_encounters_without_a_plan_still_work(self):  # AC-10
        encounter = self.encounter()
        response = self.client.get(f'{ROOT}encounters/{encounter.pk}/treatment-items/')
        self.assertEqual((response.status_code, response.json()['items']), (200, []))

    # --- concurrencia -----------------------------------------------------------------------------------------
    def _parallel(self, call, times):
        barrier = Barrier(times)

        def run(_):
            try:
                barrier.wait()
                client = APIClient()
                client.force_authenticate(self.admin)
                return call(client).status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(times) as pool:
            return list(pool.map(run, range(times)))

    def test_concurrent_numbers_are_unique(self):
        codes = self._parallel(lambda c: c.post(self.url, self.body(), format='json'), 4)
        self.assertEqual(codes, [201] * 4)
        rows = self.client.get(f'{ROOT}treatment-plans/').json()['results']
        self.assertEqual(sorted(r['number'] for r in rows), [f'PT-00000{i}' for i in range(1, 5)])

    def test_concurrent_sessions_in_one_encounter_create_one(self):
        item = self.with_proforma()['items'][0]
        encounter = self.encounter()
        codes = self._parallel(lambda c: c.post(f'{ROOT}encounters/{encounter.pk}/sessions/',
                                                {'item_id': item['id']}, format='json'), 3)
        self.assertEqual(sorted(codes), [200, 200, 201])
        self.assertEqual(TreatmentSessionModel.objects.count(), 1)

    def test_concurrent_revisions_create_one_draft(self):
        plan = self.confirmed()
        codes = self._parallel(lambda c: c.post(self.plan_url(plan, 'revision/')), 3)
        self.assertEqual(sorted(codes), [201, 409, 409])
