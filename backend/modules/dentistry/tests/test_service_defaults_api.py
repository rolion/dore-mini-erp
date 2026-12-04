"""PB-ODO-003: precarga del plan desde el catálogo de diagnósticos y sincronización con evaluaciones.

Desde v4 la configuración por condición se retiró: `configure` registra en el catálogo de diagnósticos el servicio de
los hallazgos de esa condición (texto «Dx <condición>», el que lleva todo hallazgo creado por `evaluation_with`).
"""
from decimal import Decimal
from uuid import uuid4

from django.test import TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from modules.accounts.testing import make_admin
from modules.customers.infrastructure.django.models import CustomerModel
from modules.dentistry.domain.service_defaults import clean_surfaces
from modules.dentistry.infrastructure.diagnosis_models import DiagnosisModel
from modules.dentistry.infrastructure.encounter_models import EncounterModel
from modules.dentistry.tests.clinical_helpers import intervention, link_practitioner, register_session, save_draft
from modules.dentistry.infrastructure.evaluation_models import EvaluationFindingModel, EvaluationModel
from modules.dentistry.infrastructure.models import PatientModel
from modules.modularity.infrastructure.django.repositories import DjangoCompanyModuleRepository
from modules.personnel.infrastructure.django.models import ProfessionalModel
from modules.service_catalog.infrastructure.django.models import ServiceModel

ROOT = '/api/dentistry/'


class SuggestionFixture:
    """Empresa con módulos, paciente, profesional, servicios y una evaluación confirmada (reutilizado por v2)."""

    def setUp(self):
        self.admin = make_admin(username='defaults-admin')
        self.other = make_admin(username='defaults-other')
        self.client = APIClient()
        self.client.force_authenticate(self.admin)
        self.modules = DjangoCompanyModuleRepository(self.admin.company_id)
        self.modules.enabled_keys()
        for key in ('catalog', 'services', 'dentistry'):
            self.modules.enable(key)
        company = self.admin.company_id
        self.company = company
        self.customer = CustomerModel.objects.create(company_id=company, name='Rosa Pérez')
        PatientModel.objects.create(company_id=company, customer_id=self.customer.pk, created_by=1, updated_by=1)
        self.doctor = ProfessionalModel.objects.create(company_id=company, name='Dra. Paz', created_by=1, updated_by=1)
        self.resina = self.service('Resina', '120.00')
        self.endo = self.service('Endodoncia', '500.00')
        self.corona = self.service('Corona', '900.00')
        self.configured: dict[str, ServiceModel] = {}
        self.evaluation = self.evaluation_with([(16, 'caries', 'OD'), (26, 'caries', 'O'), (36, 'crown', ''),
                                                (11, 'healthy', '')])
        self.url = f'{ROOT}patients/{self.customer.pk}/treatment-plans/'

    # --- ayudas ---------------------------------------------------------------------------------------------
    def service(self, name, price, active=True, company=None):
        return ServiceModel.objects.create(company_id=company or self.company, name=name, base_price=Decimal(price),
                                           duration_minutes=30, active=active)

    def evaluation_with(self, findings, amends=None, sequence=1, customer=None):
        row = EvaluationModel.objects.create(
            company_id=self.company, customer_id=(customer or self.customer).pk, sequence=sequence,
            status='confirmed', dentition='permanent', clinical_date='2026-12-01', created_by=1,
            created_by_name='x', amends=amends)
        for position, (piece, condition, surfaces) in enumerate(findings):
            EvaluationFindingModel.objects.create(evaluation=row, position=position, piece=piece, condition=condition,
                                                  surfaces=surfaces, diagnosis=f'Dx {condition}')
            if condition in self.configured:
                self.register(piece, condition, surfaces, self.configured[condition])
        return row

    def register(self, piece, condition, surfaces, service):
        """Entrada del catálogo de diagnósticos para el texto «Dx <condición>» (crea o cambia su servicio)."""
        DiagnosisModel.objects.update_or_create(
            company_id=self.company, piece=piece, condition=condition, surfaces=clean_surfaces(surfaces),
            diagnosis_key=f'dx {condition}', defaults={'diagnosis': f'Dx {condition}', 'service_id': service.pk})

    def configure(self, caries=None, crown=None):
        """Servicio del diagnóstico «Dx <condición>» para los hallazgos existentes y futuros de esa condición."""
        for condition, service in (('caries', caries), ('crown', crown)):
            if service is None:
                continue
            self.configured[condition] = service
            for finding in EvaluationFindingModel.objects.filter(evaluation__company_id=self.company,
                                                                 condition=condition):
                self.register(finding.piece, finding.condition, finding.surfaces, service)

    def suggestions(self, evaluation=None):
        return self.client.get(f'{self.url}suggestions/?evaluation_id={(evaluation or self.evaluation).pk}')

    def body(self, items, evaluation=None, **extra):
        return {'date': '2026-12-01', 'professional_id': str(self.doctor.pk), 'items': items,
                'evaluation_id': str((evaluation or self.evaluation).pk), **extra}

    def from_suggestions(self, evaluation=None):
        data = self.suggestions(evaluation).json()
        return [{'service_id': s['service']['id'], 'quantity': '1', 'piece': s['piece'], 'surfaces': s['surfaces'],
                 'finding_id': s['finding_id'], 'source': 'suggested'} for s in data['items']]

    def create_plan(self, items=None, **kwargs):
        response = self.client.post(self.url, self.body(items if items is not None else self.from_suggestions(),
                                                        **kwargs), format='json')
        self.assertEqual(response.status_code, 201, response.content)
        return response.json()

    def plan_url(self, plan, suffix=''):
        return f'{ROOT}treatment-plans/{plan["id"]}/{suffix}'

    @staticmethod
    def as_input(items):
        return [{'id': i['id'], 'service_id': i['service_id'], 'quantity': i['quantity'], 'piece': i['piece'],
                 'surfaces': i['surfaces'], 'phase': i['phase'], 'planned_sessions': i['planned_sessions'],
                 'observations': i['observations']} for i in items]


class PlanSuggestionsApiTests(SuggestionFixture, TransactionTestCase):
    # --- v4: la configuración por condición ya no existe ----------------------------------------------------
    def test_service_defaults_endpoint_is_gone(self):  # API-01 retirado
        self.assertEqual(self.client.get(f'{ROOT}service-defaults/').status_code, 404)

    # --- AC-02 / AC-03 precarga ----------------------------------------------------------------------------
    def test_suggestions_one_item_per_finding_and_without_service(self):  # AC-02, AC-03
        self.configure(caries=self.resina)
        data = self.suggestions().json()
        self.assertEqual([(s['piece'], s['surfaces'], s['unit_price']) for s in data['items']],
                         [(16, ['D', 'O'], '120.00'), (26, ['O'], '120.00')])
        self.assertEqual({s['finding_key'] for s in data['items']}, {'16|caries|DO', '26|caries|O'})
        self.assertNotIn('alternatives', data['items'][0])
        self.assertEqual({u['piece']: u['reason'] for u in data['without_service']},
                         {36: 'no_diagnosis_service', 11: 'state_only'})

    def test_inactive_diagnosis_service_goes_to_without_service(self):  # AC-03
        self.configure(caries=self.resina)
        self.resina.active = False
        self.resina.save()
        data = self.suggestions().json()
        self.assertEqual((data['items'], len(data['without_service'])), ([], 4))
        self.assertEqual({u['reason'] for u in data['without_service'] if u['piece'] in (16, 26)},
                         {'no_diagnosis_service'})

    def test_suggestions_validate_evaluation_and_patient(self):
        self.assertEqual(self.client.get(f'{self.url}suggestions/').status_code, 400)
        foreign = EvaluationModel.objects.create(
            company_id=uuid4(), customer_id=self.customer.pk, sequence=1, status='confirmed', dentition='permanent',
            clinical_date='2026-12-01', created_by=1, created_by_name='x')
        self.assertEqual(self.suggestions(foreign).status_code, 400)
        stranger_url = f'{ROOT}patients/{uuid4()}/treatment-plans/suggestions/?evaluation_id={self.evaluation.pk}'
        self.assertEqual(self.client.get(stranger_url).status_code, 404)

    def test_saving_suggestions_links_findings_and_never_duplicates(self):  # AC-02
        self.configure(caries=self.resina)
        plan = self.create_plan()
        self.assertEqual([(i['piece'], i['source'], i['adjusted'], i['finding']['key']) for i in plan['items']],
                         [(16, 'suggested', False, '16|caries|DO'), (26, 'suggested', False, '26|caries|O')])
        saved = self.client.put(self.plan_url(plan), self.body(self.as_input(plan['items'])), format='json')
        self.assertEqual((saved.status_code, len(saved.json()['items'])), (200, 2))
        dup = self.from_suggestions()
        response = self.client.post(self.url, self.body(dup + dup[:1]), format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('finding_id', response.json()['items'][2])

    def test_finding_must_belong_to_the_reference_evaluation(self):
        self.configure(caries=self.resina)
        other = self.evaluation_with([(16, 'caries', 'OD')], sequence=2)
        stray = EvaluationFindingModel.objects.filter(evaluation=other).first()
        items = self.from_suggestions()
        items[0]['finding_id'] = str(stray.pk)
        response = self.client.post(self.url, self.body(items), format='json')
        self.assertEqual(response.status_code, 400)
        self.assertIn('finding_id', response.json()['items'][0])

    # --- AC-03 / AC-04 ajuste manual, quitar y completar a mano ------------------------------------------
    def test_manual_item_for_a_finding_without_service_and_adjusted_flag(self):  # AC-03, AC-04
        self.configure(caries=self.resina)
        data = self.suggestions().json()
        crown_finding = next(u for u in data['without_service'] if u['piece'] == 36)
        items = self.from_suggestions()
        items[1]['service_id'] = str(self.endo.pk)  # otro servicio elegido a mano
        items.append({'service_id': str(self.corona.pk), 'quantity': '1', 'piece': 36, 'surfaces': [],
                      'finding_id': crown_finding['finding_id'], 'source': 'manual'})
        plan = self.create_plan(items)
        self.assertEqual([(i['piece'], i['adjusted'], i['source']) for i in plan['items']],
                         [(16, False, 'suggested'), (26, True, 'suggested'), (36, False, 'manual')])
        update = self.as_input(plan['items'])
        update[0]['service_id'] = str(self.endo.pk)
        changed = self.client.put(self.plan_url(plan), self.body(update), format='json').json()
        self.assertTrue(changed['items'][0]['adjusted'])
        update[0]['service_id'] = str(self.resina.pk)
        restored = self.client.put(self.plan_url(plan), self.body(update), format='json').json()
        self.assertFalse(restored['items'][0]['adjusted'])

    def test_removed_suggestion_is_not_proposed_again_by_sync(self):  # AC-04
        self.configure(caries=self.resina)
        plan = self.create_plan()
        kept = self.as_input(plan['items'])[1:]
        plan = self.client.put(self.plan_url(plan), self.body(kept), format='json').json()
        preview = self.client.get(self.plan_url(plan, 'evaluation-sync/')).json()
        self.assertEqual((preview['changed'], preview['add']), (False, []))

    # --- AC-05 sincronización -------------------------------------------------------------------------------
    def amended(self):
        """Enmienda: 16 cambia de superficie, 26 desaparece y aparece una caries en 46."""
        return self.evaluation_with([(16, 'caries', 'O'), (36, 'crown', ''), (46, 'caries', 'D')],
                                    amends=self.evaluation, sequence=2)

    def test_sync_preview_review_required_then_applied_idempotently(self):  # AC-05
        self.configure(caries=self.resina)
        items = self.from_suggestions()
        items[1]['service_id'] = str(self.endo.pk)  # el 26 queda ajustado a mano
        plan = self.create_plan(items)
        newer = self.amended()
        detail = self.client.get(self.plan_url(plan)).json()
        self.assertEqual(detail['latest_evaluation'], {'id': str(newer.pk), 'sequence': 2})
        preview = self.client.get(self.plan_url(plan, 'evaluation-sync/')).json()
        self.assertTrue(preview['changed'])
        self.assertEqual(sorted(a['piece'] for a in preview['add']), [16, 46])
        self.assertEqual([r['piece_label'] for r in preview['remove']], ['16-DO'])
        self.assertEqual([(r['piece_label'], r['reason']) for r in preview['review']],
                         [('26-O', 'finding_removed')])
        blocked = self.client.post(self.plan_url(plan, 'evaluation-sync/'), {}, format='json')
        self.assertEqual((blocked.status_code, blocked.json()['code']), (409, 'review_required'))
        self.assertEqual(len(self.client.get(self.plan_url(plan)).json()['items']), 2)  # sin cambios
        review_id = preview['review'][0]['item_id']
        applied = self.client.post(self.plan_url(plan, 'evaluation-sync/'),
                                   {'resolutions': {review_id: 'keep'}}, format='json')
        self.assertEqual(applied.status_code, 200, applied.content)
        body = applied.json()
        self.assertEqual(body['evaluation_id'], str(newer.pk))
        self.assertEqual(sorted((i['piece_label'], i['source']) for i in body['items']),
                         [('16-O', 'suggested'), ('26-O', 'manual'), ('46-D', 'suggested')])
        again = self.client.get(self.plan_url(plan, 'evaluation-sync/')).json()
        self.assertEqual((again['changed'], again['add'], again['remove'], again['review']), (False, [], [], []))
        repeated = self.client.post(self.plan_url(plan, 'evaluation-sync/'), {}, format='json')
        self.assertEqual(len(repeated.json()['items']), 3)

    def test_sync_rejects_unknown_resolution_foreign_chain_and_non_draft(self):  # AC-05, AC-09
        self.configure(caries=self.resina)
        plan = self.create_plan()
        self.amended()
        bad = self.client.post(self.plan_url(plan, 'evaluation-sync/'),
                               {'resolutions': {str(uuid4()): 'keep'}}, format='json')
        self.assertEqual(bad.status_code, 400)
        stray = self.evaluation_with([(16, 'caries', 'O')], sequence=3)
        outside = self.client.post(self.plan_url(plan, 'evaluation-sync/'),
                                   {'evaluation_id': str(stray.pk)}, format='json')
        self.assertEqual((outside.status_code, 'evaluation_id' in outside.json()), (400, True))
        self.assertEqual(self.client.post(self.plan_url(plan, 'confirm/')).status_code, 200)
        locked = self.client.post(self.plan_url(plan, 'evaluation-sync/'), {}, format='json')
        self.assertEqual((locked.status_code, locked.json()['code']), (409, 'plan_not_draft'))
        self.assertEqual(self.client.get(self.plan_url(plan, 'evaluation-sync/')).status_code, 409)

    # --- AC-07 confirmar -----------------------------------------------------------------------------------
    def test_confirm_requires_reference_evaluation(self):  # AC-07
        self.configure(caries=self.resina)
        manual = [{'service_id': str(self.resina.pk), 'quantity': '1', 'piece': 16, 'surfaces': ['O']}]
        body = self.body(manual)
        del body['evaluation_id']
        plan = self.client.post(self.url, body, format='json').json()
        refused = self.client.post(self.plan_url(plan, 'confirm/'))
        self.assertEqual((refused.status_code, 'evaluation_id' in refused.json()), (400, True))
        linked = self.client.put(self.plan_url(plan), self.body(self.as_input(plan['items'])), format='json')
        self.assertEqual(linked.status_code, 200)
        self.assertEqual(self.client.post(self.plan_url(plan, 'confirm/')).status_code, 200)
        orphan = dict(self.body(self.from_suggestions()))
        del orphan['evaluation_id']  # un hallazgo exige la evaluación de referencia
        self.assertEqual(self.client.post(self.url, orphan, format='json').status_code, 400)

    # --- AC-06 / AC-08 proforma presentada y sesión -----------------------------------------------------
    def test_presented_proforma_is_untouched_and_only_the_accepted_item_starts(self):  # AC-06, AC-08
        self.configure(caries=self.resina)
        plan = self.create_plan()
        self.client.post(self.plan_url(plan, 'confirm/'))
        plan = self.client.post(self.plan_url(plan, 'generate-proforma/')).json()
        proforma = plan['proforma']
        self.assertEqual(self.client.post(f'{ROOT}proformas/{proforma["id"]}/present/').status_code, 200)
        before = self.client.get(f'{ROOT}proformas/{proforma["id"]}/').json()['lines']
        self.configure(caries=self.endo)
        self.resina.base_price = Decimal('999.00')
        self.resina.save()
        self.amended()
        after = self.client.get(f'{ROOT}proformas/{proforma["id"]}/').json()['lines']
        self.assertEqual([(l['description'], l['unit_price']) for l in before],
                         [(l['description'], l['unit_price']) for l in after])
        accept = self.client.post(f'{ROOT}proformas/{proforma["id"]}/decisions/', {
            'idempotency_key': str(uuid4()), 'decision': 'accepted', 'line_ids': [after[0]['id']],
            'accepted_by_name': 'Rosa Pérez', 'medium': 'in_person'}, format='json')
        self.assertEqual(accept.status_code, 201, accept.content)
        detail = self.client.get(self.plan_url(plan)).json()
        encounter = EncounterModel.objects.create(
            company_id=self.company, appointment_id=uuid4(), customer_id=self.customer.pk,
            professional_id=self.doctor.pk, status='in_progress', started_at=timezone.now(), started_by=1,
            started_by_name='x')
        link_practitioner(self.admin, self.doctor)
        ok = register_session(self.client, encounter, detail['items'][0]['id'])
        self.assertEqual(ok.status_code, 200, ok.content)
        blocked = save_draft(self.client, EncounterModel.objects.create(
            company_id=self.company, appointment_id=uuid4(), customer_id=self.customer.pk,
            professional_id=self.doctor.pk, status='in_progress', started_at=timezone.now(), started_by=1,
            started_by_name='x'), [intervention(detail['items'][1]['id'])])
        self.assertEqual((blocked.status_code, blocked.json()['code']), (409, 'item_not_eligible'))

    # --- AC-09 aislamiento y permisos ----------------------------------------------------------------------
    def test_isolation_permissions_and_modules(self):  # AC-09
        self.configure(caries=self.resina)
        stranger = APIClient()
        stranger.force_authenticate(self.other)
        suggestions = f'{self.url}suggestions/?evaluation_id={self.evaluation.pk}'
        self.assertEqual(stranger.get(suggestions).status_code, 403)  # sin módulos
        modules = DjangoCompanyModuleRepository(self.other.company_id)
        modules.enabled_keys()
        for key in ('catalog', 'services', 'dentistry'):
            modules.enable(key)
        self.assertEqual(stranger.get(suggestions).status_code, 404)
        plan = self.create_plan()
        self.assertEqual(stranger.get(self.plan_url(plan, 'evaluation-sync/')).status_code, 404)
        self.modules.disable('services')
        response = self.client.get(suggestions)
        self.assertEqual((response.status_code, response.json()['code']), (403, 'module_disabled'))
        self.assertIn(APIClient().get(suggestions).status_code, (401, 403))
