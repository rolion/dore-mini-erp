import hashlib
import shutil
import tempfile
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase

from modules.accounts.testing import authenticate, make_admin, make_company
from modules.customers.infrastructure.django.models import CustomerModel
from modules.dentistry.domain.clinical_documents import MAX_BYTES
from modules.dentistry.infrastructure.clinical_document_models import (
    ClinicalDocumentModel, ClinicalDocumentVersionModel,
)
from modules.dentistry.infrastructure.clinical_document_repository import DjangoClinicalDocumentRepository
from modules.dentistry.infrastructure.encounter_models import EncounterModel
from modules.dentistry.infrastructure.evaluation_models import EvaluationModel
from modules.dentistry.infrastructure.treatment_plan_models import TreatmentPlanModel

ROOT = '/api/dentistry/'
JPG = b'\xff\xd8\xff\xe0' + b'jpeg-bytes' * 10
PNG = b'\x89PNG\r\n\x1a\n' + b'png-bytes' * 10
PDF = b'%PDF-1.7\n' + b'pdf-bytes' * 10


def enable(client):
    for key in ('dentistry', 'services'):
        assert client.post(f'/api/modules/{key}/enable/', {}, format='json').status_code == 200


class Base(APITestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix='clinical-docs-')
        self.addCleanup(shutil.rmtree, self.root, ignore_errors=True)
        settings_override = override_settings(CLINICAL_FILES_ROOT=self.root)
        settings_override.enable()
        self.addCleanup(settings_override.disable)
        self.company = make_company()
        self.user = make_admin(self.company)
        authenticate(self.client, self.user)
        enable(self.client)
        self.customer = self.patient('Ana')
        self.url = f'{ROOT}patients/{self.customer.id}/documents/'

    def patient(self, name):
        customer = CustomerModel.objects.create(company_id=self.company.id, name=name, phone='+59176543210')
        response = self.client.post(ROOT + 'patients/', {'customer_id': str(customer.id)}, format='json')
        assert response.status_code == 201, response.content
        return customer

    def files_on_disk(self):
        return [p for p in Path(self.root).rglob('*') if p.is_file()]

    def body(self, content=JPG, name='rx.jpg', **extra):
        data = {'file': SimpleUploadedFile(name, content), 'title': 'Panorámica', 'doc_type': 'RADIOGRAPH',
                'study_date': '2026-11-30'}
        data.update(extra)
        return data

    def upload(self, url=None, **kwargs):
        return self.client.post(url or self.url, self.body(**kwargs), format='multipart')

    def created(self, **kwargs):
        response = self.upload(**kwargs)
        self.assertEqual(response.status_code, 201, response.content)
        return response.json()

    def file_url(self, document, version_id=None, disposition=''):
        version_id = version_id or document['current']['id']
        suffix = f'?disposition={disposition}' if disposition else ''
        return f"{ROOT}documents/{document['id']}/versions/{version_id}/file/{suffix}"


class UploadAndDownloadTests(Base):
    def test_upload_registers_metadata_ac01(self):
        document = self.created(description='Control', name='C:\\fake\\pano.jpg')
        current = document['current']
        self.assertEqual(document['doc_type'], 'RADIOGRAPH')
        self.assertIsNone(document['link'])
        self.assertEqual((current['version'], current['title'], current['study_date']), (1, 'Panorámica', '2026-11-30'))
        self.assertEqual((current['content_type'], current['size_bytes']), ('image/jpeg', len(JPG)))
        self.assertEqual(current['original_filename'], 'pano.jpg')
        self.assertEqual(current['uploaded_by_name'], 'ana')
        self.assertTrue(current['uploaded_at'])
        listed = self.client.get(self.url).json()
        self.assertEqual(listed['count'], 1)
        self.assertEqual(listed['results'][0]['id'], document['id'])
        row = ClinicalDocumentVersionModel.objects.get()
        self.assertEqual(row.company_id, self.company.id)
        self.assertEqual(row.storage_key, f"{self.company.id}/{document['id']}/{current['id']}")

    def test_download_returns_same_bytes_with_security_headers_ac02(self):
        for content, name, content_type in ((JPG, 'rx.jpg', 'image/jpeg'), (PNG, 'p.PNG', 'image/png'),
                                            (PDF, 'informe.pdf', 'application/pdf')):
            document = self.created(content=content, name=name)
            response = self.client.get(self.file_url(document, disposition='attachment'))
            self.assertEqual(response.status_code, 200)
            body = b''.join(response.streaming_content)
            self.assertEqual(hashlib.sha256(body).hexdigest(), hashlib.sha256(content).hexdigest())
            self.assertEqual(response['Content-Type'], content_type)
            self.assertTrue(response['Content-Disposition'].startswith('attachment;'))
            self.assertEqual(response['X-Content-Type-Options'], 'nosniff')
            self.assertIn('sandbox', response['Content-Security-Policy'])
            self.assertEqual(response['Cache-Control'], 'private, no-store')
        inline = self.client.get(self.file_url(document))
        self.assertTrue(inline['Content-Disposition'].startswith('inline;'))
        self.assertEqual(self.client.get(self.file_url(document, disposition='x')).status_code, 400)

    def test_client_content_type_is_ignored_edge03(self):
        upload = SimpleUploadedFile('rx.png', PNG, content_type='text/html')
        response = self.client.post(self.url, {**self.body(), 'file': upload}, format='multipart')
        self.assertEqual(response.json()['current']['content_type'], 'image/png')

    def test_rejected_files_leave_nothing_ac03(self):
        cases = [(b'\xff\xd8\xff' + b'0' * MAX_BYTES, 'big.jpg'), (b'', 'empty.jpg'), (b'GIF89a...', 'x.gif'),
                 (b'<html><script>', 'fake.pdf'), (PNG, 'swap.jpg'), (JPG, 'scan.dcm')]
        for content, name in cases:
            response = self.upload(content=content, name=name)
            self.assertEqual(response.status_code, 400, name)
            self.assertIn('file', response.json(), name)
        self.assertEqual(self.client.post(self.url, {k: v for k, v in self.body().items() if k != 'file'},
                                          format='multipart').status_code, 400)
        self.assertFalse(ClinicalDocumentModel.objects.exists())
        self.assertFalse(ClinicalDocumentVersionModel.objects.exists())
        self.assertEqual(self.files_on_disk(), [])

    def test_invalid_metadata_rejected_before_writing(self):
        future = (timezone.localdate() + timedelta(days=1)).isoformat()
        for extra, field in (({'title': '  '}, 'title'), ({'study_date': future}, 'study_date'),
                             ({'doc_type': 'X'}, 'doc_type')):
            response = self.upload(**extra)
            self.assertEqual(response.status_code, 400)
            self.assertIn(field, response.json())
        self.assertEqual(self.files_on_disk(), [])

    def test_registration_failure_removes_written_file_edge04(self):
        with patch.object(DjangoClinicalDocumentRepository, 'create', side_effect=RuntimeError('db down')):
            with self.assertRaises(RuntimeError):
                self.upload()
        self.assertEqual(self.files_on_disk(), [])
        self.assertFalse(ClinicalDocumentModel.objects.exists())

    def test_missing_file_on_disk_is_404_edge07(self):
        document = self.created()
        for path in self.files_on_disk():
            path.unlink()
        response = self.client.get(self.file_url(document))
        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.json()['code'], 'file_missing')

    def test_policy_ac08(self):
        data = self.client.get(f'{ROOT}documents/policy/').json()
        self.assertEqual(data['max_bytes'], MAX_BYTES)
        self.assertIn('pdf', {f['extension'] for f in data['formats']})


class IsolationTests(Base):
    def test_other_company_gets_404_ac04(self):
        document = self.created()
        other = make_admin(make_company('Otra'), username='otro')
        authenticate(self.client, other)
        enable(self.client)
        self.assertEqual(self.client.get(f"{ROOT}documents/{document['id']}/").status_code, 404)
        self.assertEqual(self.client.get(self.file_url(document)).status_code, 404)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.upload().status_code, 404)
        replace = self.client.post(f"{ROOT}documents/{document['id']}/versions/",
                                   {**self.body(), 'expected_version': 1}, format='multipart')
        self.assertEqual(replace.status_code, 404)

    def test_user_without_clinical_access_gets_403_ac04(self):
        document = self.created()
        self.user.role = 'reception'
        self.user.save()
        for url in (self.url, f"{ROOT}documents/{document['id']}/", self.file_url(document),
                    f'{ROOT}documents/policy/'):
            self.assertEqual(self.client.get(url).status_code, 403, url)
        self.user.role = 'admin'
        self.user.save()
        with patch('config.permissions.has_clinical_access', return_value=False):
            self.assertEqual(self.client.get(self.file_url(document)).status_code, 403)
            self.assertEqual(self.upload().status_code, 403)

    def test_anonymous_and_disabled_module(self):
        document = self.created()
        self.client.post('/api/modules/dentistry/disable/')
        response = self.client.get(self.file_url(document))
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()['code'], 'module_disabled')
        self.client.credentials()
        self.assertEqual(self.client.get(self.file_url(document)).status_code, 401)

    def test_unknown_patient_edge06(self):
        self.assertEqual(self.client.get(f'{ROOT}patients/{uuid4()}/documents/').status_code, 404)
        self.assertEqual(self.upload(url=f'{ROOT}patients/{uuid4()}/documents/').status_code, 404)


class LinkTests(Base):
    def links_for(self, customer):
        company_id, today = self.company.id, timezone.localdate()
        encounter = EncounterModel.objects.create(
            company_id=company_id, appointment_id=uuid4(), customer_id=customer.id, professional_id=uuid4(),
            started_at=timezone.now(), started_by=self.user.pk, started_by_name='ana')
        evaluation = EvaluationModel.objects.create(
            company_id=company_id, customer_id=customer.id, sequence=1, dentition='permanent', clinical_date=today,
            created_by=self.user.pk, created_by_name='ana', encounter=encounter)
        plan = TreatmentPlanModel.objects.create(company_id=company_id, number='PT-0001', version=2,
                                                 customer_id=customer.id, patient_name=customer.name, date=today)
        return {'encounter': encounter, 'evaluation': evaluation, 'treatment_plan': plan}

    def test_link_to_same_patient_records_ac05(self):
        links = self.links_for(self.customer)
        for link_type, row in links.items():
            document = self.created(link_type=link_type, link_id=str(row.id))
            self.assertEqual((document['link']['type'], document['link']['id']), (link_type, str(row.id)))
        plan_link = self.client.get(self.url, {'link_type': 'treatment_plan'}).json()['results'][0]['link']
        self.assertEqual(plan_link['label'], 'PT-0001 v2')
        options = self.client.get(f'{self.url}links/').json()
        self.assertEqual({o['type'] for o in options}, set(links))

    def test_link_of_other_patient_or_company_rejected_ac05(self):
        other = self.links_for(self.patient('Carlos'))
        foreign = EvaluationModel.objects.create(
            company_id=uuid4(), customer_id=self.customer.id, sequence=1, dentition='permanent',
            clinical_date=date(2026, 1, 1), created_by=1, created_by_name='x')
        for link_type, link_id in [*((k, v.id) for k, v in other.items()), ('evaluation', foreign.id)]:
            response = self.upload(link_type=link_type, link_id=str(link_id))
            self.assertEqual(response.status_code, 400)
            self.assertIn('link', response.json())
        self.assertEqual(self.upload(link_type='encounter').status_code, 400)
        self.assertFalse(ClinicalDocumentModel.objects.exists())
        self.assertEqual(self.files_on_disk(), [])

    def test_only_current_records_are_linkable_api07(self):
        links = self.links_for(self.customer)
        links['treatment_plan'].status = 'superseded'
        links['treatment_plan'].save()
        links['encounter'].status = 'cancelled'
        links['encounter'].save()
        options = self.client.get(f'{self.url}links/').json()
        self.assertEqual([o['type'] for o in options], ['evaluation'])
        for link_type in ('treatment_plan', 'encounter'):
            response = self.upload(link_type=link_type, link_id=str(links[link_type].id))
            self.assertEqual(response.status_code, 400)
            self.assertIn('link', response.json())
        self.assertEqual(self.created(link_type='evaluation', link_id=str(links['evaluation'].id))['link']['type'],
                         'evaluation')


class ReplaceTests(Base):
    def replace(self, document, expected=1, **kwargs):
        data = {**self.body(**kwargs), 'expected_version': expected}
        return self.client.post(f"{ROOT}documents/{document['id']}/versions/", data, format='multipart')

    def test_replace_keeps_history_ac06(self):
        document = self.created()
        response = self.replace(document, content=PDF, name='informe.pdf', title='Panorámica corregida')
        self.assertEqual(response.status_code, 201, response.content)
        data = response.json()
        self.assertEqual(data['versions_count'], 2)
        v2, v1 = data['versions']
        self.assertEqual((v2['version'], v2['replaces_id'], v2['title']), (2, v1['id'], 'Panorámica corregida'))
        self.assertEqual(data['current']['id'], v2['id'])
        old = self.client.get(self.file_url(document, v1['id']))
        self.assertEqual(b''.join(old.streaming_content), JPG)
        listed = self.client.get(self.url).json()
        self.assertEqual(listed['count'], 1)
        self.assertEqual(listed['results'][0]['current']['version'], 2)
        self.assertEqual(len(self.files_on_disk()), 2)

    def test_stale_expected_version_conflicts_edge05(self):
        document = self.created()
        self.assertEqual(self.replace(document).status_code, 201)
        response = self.replace(document, expected=1)
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()['code'], 'version_conflict')
        self.assertEqual(len(self.files_on_disk()), 2)

    def test_replace_with_invalid_file_creates_nothing(self):
        document = self.created()
        self.assertEqual(self.replace(document, content=b'nope', name='x.pdf').status_code, 400)
        self.assertEqual(ClinicalDocumentVersionModel.objects.count(), 1)
        self.assertEqual(len(self.files_on_disk()), 1)


class FilterAndArchiveTests(Base):
    def test_filters_and_pagination_ac07(self):
        encounter = EncounterModel.objects.create(
            company_id=self.company.id, appointment_id=uuid4(), customer_id=self.customer.id,
            professional_id=uuid4(), started_at=timezone.now(), started_by=1, started_by_name='ana')
        self.created(study_date='2026-01-10')
        self.created(study_date='2026-05-10', doc_type='CONSENT', name='c.pdf', content=PDF)
        linked = self.created(study_date='2026-09-10', link_type='encounter', link_id=str(encounter.id))

        def ids(**params):
            return [r['id'] for r in self.client.get(self.url, params).json()['results']]

        self.assertEqual(len(ids()), 3)
        self.assertEqual(ids()[0], linked['id'])  # fecha del estudio descendente
        self.assertEqual(len(ids(type='CONSENT')), 1)
        self.assertEqual(len(ids(study_from='2026-05-01', study_to='2026-06-01')), 1)
        self.assertEqual(ids(link_type='encounter', link_id=str(encounter.id)), [linked['id']])
        self.assertEqual(len(ids(link_type='none')), 2)
        page = self.client.get(self.url, {'page_size': 2}).json()
        self.assertEqual((page['count'], len(page['results'])), (3, 2))
        for bad in ({'type': 'X'}, {'study_from': 'ayer'}, {'link_type': 'sale'}, {'page': '0'}):
            self.assertEqual(self.client.get(self.url, bad).status_code, 400)

    def test_archived_patient_reads_but_cannot_write_ac12(self):
        document = self.created()
        self.assertEqual(self.client.post(f'{ROOT}patients/{self.customer.id}/archive/').status_code, 200)
        response = self.upload()
        self.assertEqual(response.status_code, 400)
        self.assertIn('patient', response.json())
        replace = self.client.post(f"{ROOT}documents/{document['id']}/versions/",
                                   {**self.body(), 'expected_version': 1}, format='multipart')
        self.assertEqual(replace.status_code, 400)
        self.assertIn('patient', replace.json())
        detail = self.client.get(f"{ROOT}documents/{document['id']}/").json()
        self.assertFalse(detail['patient_active'])
        self.assertEqual(self.client.get(self.file_url(document)).status_code, 200)
        self.assertEqual(len(self.files_on_disk()), 1)
