"""PB-ODO-003 v2: catálogo de diagnósticos (AC-11, AC-12) y servicio del diagnóstico en la sugerencia (AC-16)."""
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TransactionTestCase

from modules.dentistry.infrastructure.diagnosis_models import DiagnosisModel
from modules.dentistry.infrastructure.evaluation_models import EvaluationFindingModel
from modules.personnel.infrastructure.django.models import SpecialtyModel
from modules.service_catalog.infrastructure.django.models import ServiceModel

from .test_service_defaults_api import ROOT, SuggestionFixture

TOOTH_11, TOOTH_16 = 'Incisivo central superior derecho', 'Primer molar superior derecho'
ROWS = [
    ('Nombre diente', 'Pieza', 'Hallazgo', 'Superficie', 'Diagnóstico', 'Servicio posible'),
    (TOOTH_11, '11', 'CAR · Caries', 'M · Mesial', 'Caries proximal mesial sin cavidad', 'Infiltración de resina'),
    (TOOTH_11, '11', 'CAR · Caries', 'M · Mesial', 'Caries proximal mesial cavitada', 'resina'),
    (TOOTH_11, '11', 'SAN · Sano', 'Toda la pieza', 'Pieza sin hallazgos clínicos', '—'),
    (TOOTH_11, '11', 'AUS · Ausente', 'No aplica', 'Pieza ausente por extracción previa', 'Corona'),
    (TOOTH_11, '11', 'OTR · Otro', 'V · Vestibular, zona cervical', 'Lesión cervical no cariosa',
     'Restauración cervical con resina'),
    (TOOTH_11, '11', 'S/E · Sin evaluar', 'No registrada', 'Evaluación pendiente', '—'),
    (TOOTH_16, '16', 'CAR · Caries', 'D + O · Distal y oclusal', 'Caries proximal distal con extensión oclusal',
     'Resina'),
]
CSV = '﻿' + ''.join(','.join(f'"{cell}"' for cell in row) + '\n' for row in ROWS)
HEAD_V3 = ROWS[0] + ('Especialidad odontológica', 'precio_servicio', 'duracion')
ROWS_V3 = [
    HEAD_V3,
    (TOOTH_16, '16', 'CAR · Caries', 'O · Oclusal', 'Caries de fosas', 'Sellado de fosas', 'Odontología general',
     '80,50', '20'),
    (TOOTH_16, '16', 'CAR · Caries', 'M · Mesial', 'Caries mesial', 'Sellado de fosas', 'Otra', '999', '99'),
    (TOOTH_16, '16', 'CAR · Caries', 'D · Distal', 'Caries distal', 'Resina', 'Operatoria dental', '1', '5'),
    (TOOTH_16, '16', 'CAR · Caries', 'V · Vestibular', 'Caries vestibular', 'Viejo', 'Operatoria dental', '1', '5'),
    (TOOTH_16, '16', 'OBT · Obturación', 'O · Oclusal', 'Obturación desadaptada', 'Sin precio', 'Operatoria dental',
     '', '30'),
]
CSV_V3 = ''.join(';'.join(row) + '\r\n' for row in ROWS_V3)  # como lo guarda Excel: «;» y Windows-1252


class DiagnosesApiTests(SuggestionFixture, TransactionTestCase):
    """Misma preparación (empresa, paciente, servicios Resina/Endodoncia/Corona) que el caso de PB-ODO-003."""

    def post_dx(self, **overrides):
        body = {'piece': 16, 'condition': 'caries', 'surfaces': ['O', 'D'], 'diagnosis': 'Caries distal y oclusal',
                'service_id': str(self.resina.pk), **overrides}
        return self.client.post(f'{ROOT}diagnoses/', body, format='json')

    def upload(self, text=CSV, name='diagnosticos.csv', encoding='utf-8'):
        return self.client.post(f'{ROOT}diagnoses/import/',
                                {'file': SimpleUploadedFile(name, text.encode(encoding), content_type='text/csv')},
                                format='multipart')

    # --- AC-11 ---------------------------------------------------------------------------------------------
    def test_dx_create_list_filter_update_and_delete(self):
        created = self.post_dx()
        self.assertEqual(created.status_code, 201, created.content)
        dx = created.json()
        self.assertEqual((dx['surfaces'], dx['service']['name']), (['D', 'O'], 'Resina'))
        self.post_dx(piece=11, condition='crown', surfaces=[], diagnosis='Corona descementada', service_id=None)
        listed = self.client.get(f'{ROOT}diagnoses/?piece=16').json()
        self.assertEqual((listed['count'], listed['results'][0]['id']), (1, dx['id']))
        self.assertEqual(self.client.get(f'{ROOT}diagnoses/?condition=crown&q=descem').json()['count'], 1)
        updated = self.client.put(f'{ROOT}diagnoses/{dx["id"]}/', {
            'piece': 16, 'condition': 'caries', 'surfaces': ['O'], 'diagnosis': 'Caries oclusal',
            'service_id': str(self.endo.pk)}, format='json')
        self.assertEqual(updated.status_code, 200, updated.content)
        self.assertEqual((updated.json()['surfaces'], updated.json()['service']['name']), (['O'], 'Endodoncia'))
        self.assertEqual(self.client.delete(f'{ROOT}diagnoses/{dx["id"]}/').status_code, 204)
        self.assertEqual(self.client.delete(f'{ROOT}diagnoses/{dx["id"]}/').status_code, 404)

    def test_dx_invalid_and_duplicate_entries_answer_400_by_field(self):
        inactive = self.service('Viejo', '10.00', active=False)
        foreign = self.service('Ajeno', '10.00', company=self.other.company_id)
        self.assertIn('surfaces', self.post_dx(surfaces=['P', 'L']).json())
        self.assertIn('condition', self.post_dx(condition='nope').json())
        self.assertIn('piece', self.post_dx(piece=19).json())
        self.assertIn('service_id', self.post_dx(service_id=str(inactive.pk)).json())
        self.assertIn('service_id', self.post_dx(service_id=str(foreign.pk)).json())
        self.assertEqual(self.post_dx().status_code, 201)
        duplicate = self.post_dx(diagnosis='  caries DISTAL y oclusal ')
        self.assertEqual(duplicate.status_code, 400)
        self.assertIn('diagnosis', duplicate.json())

    def test_dx_isolation_and_module_gate(self):  # AC-09 para la sección
        dx = self.post_dx().json()
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(f'{ROOT}diagnoses/').status_code, 403)  # sin módulos habilitados
        modules = type(self.modules)(self.other.company_id)
        modules.enabled_keys()
        for key in ('catalog', 'services', 'dentistry'):
            modules.enable(key)
        self.assertEqual(self.client.get(f'{ROOT}diagnoses/').json()['count'], 0)
        self.assertEqual(self.client.delete(f'{ROOT}diagnoses/{dx["id"]}/').status_code, 404)

    # --- AC-12 ---------------------------------------------------------------------------------------------
    def test_dx_import_links_services_by_name_and_is_idempotent(self):
        result = self.upload()
        self.assertEqual(result.status_code, 200, result.content)
        data = result.json()
        self.assertEqual((data['created'], data['existing']), (6, 0))
        self.assertEqual([s['row'] for s in data['skipped']], [7])
        self.assertEqual(data['services_not_found'], ['Infiltración de resina', 'Restauración cervical con resina'])
        rows = {r.diagnosis: r for r in DiagnosisModel.objects.filter(company_id=self.company)}
        # el nombre se compara sin distinguir mayúsculas
        self.assertEqual(rows['Caries proximal mesial cavitada'].service_id, self.resina.pk)
        self.assertIsNone(rows['Caries proximal mesial sin cavidad'].service_id)
        self.assertEqual((rows['Pieza ausente por extracción previa'].surfaces,
                          rows['Caries proximal distal con extensión oclusal'].surfaces), ('', 'DO'))
        again = self.upload().json()
        self.assertEqual((again['created'], again['existing']), (0, 6))
        self.assertEqual(DiagnosisModel.objects.filter(company_id=self.company).count(), 6)

    def test_dx_import_rejects_invalid_files(self):
        self.assertIn('file', self.upload(name='x.txt').json())
        self.assertIn('file', self.upload(text='"Pieza","Hallazgo"\n"11","CAR"\n').json())
        self.assertIn('file', self.client.post(f'{ROOT}diagnoses/import/', {}, format='multipart').json())
        self.assertFalse(DiagnosisModel.objects.exists())

    # --- AC-17 (v3) ---------------------------------------------------------------------------------------
    def test_dx_import_creates_missing_services_and_specialties_without_touching_existing(self):
        self.modules.enable('personnel')
        self.service('Viejo', '10.00', active=False)
        result = self.upload(CSV_V3, encoding='cp1252')
        self.assertEqual(result.status_code, 200, result.content)
        data = result.json()
        self.assertEqual((data['created'], data['services_created'], data['specialties_created']),
                         (5, ['Sellado de fosas'], ['Odontología general']))
        self.assertEqual(data['services_not_found'], ['Sin precio', 'Viejo'])
        sellado = ServiceModel.objects.get(company_id=self.company, name='Sellado de fosas')
        specialty = SpecialtyModel.objects.get(company_id=self.company, name='Odontología general')
        # primera fila del servicio: «80,50» y 20 minutos; la especialidad recién creada
        self.assertEqual((sellado.base_price, sellado.duration_minutes, sellado.specialty_id, sellado.active),
                         (Decimal('80.50'), 20, specialty.id, True))
        self.resina.refresh_from_db()
        self.assertEqual((self.resina.base_price, self.resina.duration_minutes), (Decimal('120.00'), 30))
        rows = {r.diagnosis: r.service_id for r in DiagnosisModel.objects.filter(company_id=self.company)}
        self.assertEqual((rows['Caries de fosas'], rows['Caries mesial'], rows['Caries distal']),
                         (sellado.pk, sellado.pk, self.resina.pk))
        self.assertIsNone(rows['Caries vestibular'])  # el inactivo no se duplica ni se enlaza
        again = self.upload(CSV_V3, encoding='cp1252').json()
        self.assertEqual((again['created'], again['services_created'], again['specialties_created']), (0, [], []))
        self.assertEqual(ServiceModel.objects.filter(company_id=self.company, name='Sellado de fosas').count(), 1)
        self.assertEqual(SpecialtyModel.objects.filter(company_id=self.company).count(), 1)

    def test_dx_import_cuts_long_specialty_names_to_150_characters(self):
        self.modules.enable('personnel')
        long_name = 'Odontología ' + 'muy larga ' * 20
        rows = [HEAD_V3, (TOOTH_16, '16', 'CAR · Caries', 'O · Oclusal', 'Caries de fosas', 'Sellado de fosas',
                          long_name, '80', '20')]
        result = self.upload(''.join(';'.join(row) + '\r\n' for row in rows), encoding='cp1252')
        self.assertEqual(result.status_code, 200, result.content)
        cut = ' '.join(long_name.split())[:150].rstrip()
        self.assertEqual(result.json()['specialties_created'], [cut])
        specialty = SpecialtyModel.objects.get(company_id=self.company)
        self.assertEqual((len(specialty.name), specialty.name), (len(cut), cut))
        sellado = ServiceModel.objects.get(company_id=self.company, name='Sellado de fosas')
        self.assertEqual(sellado.specialty_id, specialty.id)

    def test_dx_import_creates_services_without_specialty_when_personnel_is_off(self):
        data = self.upload(CSV_V3, encoding='cp1252').json()
        self.assertEqual((data['services_created'], data['specialties_created']), (['Sellado de fosas', 'Viejo'], []))
        self.assertIsNone(ServiceModel.objects.get(company_id=self.company, name='Sellado de fosas').specialty_id)
        self.assertFalse(SpecialtyModel.objects.exists())

    # --- AC-16 ---------------------------------------------------------------------------------------------
    def test_dx_suggestion_prefers_the_diagnosis_service(self):
        self.configure(caries=self.resina, crown=self.corona)
        evaluation = self.evaluation_with([], sequence=2)
        EvaluationFindingModel.objects.create(evaluation=evaluation, position=0, piece=16, condition='caries',
                                              surfaces='O', diagnosis='Caries  oclusal profunda')
        EvaluationFindingModel.objects.create(evaluation=evaluation, position=1, piece=26, condition='missing',
                                              diagnosis='Ausente')
        EvaluationFindingModel.objects.create(evaluation=evaluation, position=2, piece=17, condition='caries',
                                              surfaces='O', diagnosis='Sin catálogo')
        self.post_dx(surfaces=['O'], diagnosis='Caries oclusal profunda', service_id=str(self.endo.pk))
        self.post_dx(piece=26, condition='missing', surfaces=[], diagnosis='ausente', service_id=str(self.corona.pk))
        data = self.suggestions(evaluation).json()
        by_piece = {s['piece']: s for s in data['items']}
        self.assertEqual({p: s['service']['name'] for p, s in by_piece.items()},
                         {16: 'Endodoncia', 26: 'Corona', 17: 'Resina'})
        self.assertEqual({p: s['basis'] for p, s in by_piece.items()},
                         {16: 'diagnosis', 26: 'diagnosis', 17: 'condition'})
        self.assertEqual([a['name'] for a in by_piece[16]['alternatives']], ['Resina'])
        self.assertEqual(data['without_service'], [])
        plan = self.create_plan(self.from_suggestions(evaluation), evaluation=evaluation)
        self.assertEqual([i['adjusted'] for i in plan['items']], [False, False, False])
        again = self.client.post(self.url, self.body(self.from_suggestions(evaluation), evaluation=evaluation),
                                 format='json')
        self.assertEqual(again.status_code, 201)  # otro plan; dentro del mismo plan no se duplica (AC-02)
        items = self.as_input(plan['items'])
        items[0]['service_id'] = str(self.resina.pk)  # el resuelto era Endodoncia: ahora es ajuste manual
        updated = self.client.put(self.plan_url(plan), self.body(items, evaluation=evaluation), format='json').json()
        self.assertEqual([i['adjusted'] for i in updated['items']], [True, False, False])
