from datetime import date

from django.test import SimpleTestCase

from modules.dentistry.domain.clinical_documents import (
    MAX_BYTES, ClinicalDocumentValidationError, ClinicalDocumentVersionConflict, clean_filename, detect_format,
    next_version, policy, validate_classification, validate_file, validate_metadata,
)

JPG, PNG, PDF = b'\xff\xd8\xff\xe0rest', b'\x89PNG\r\n\x1a\nrest', b'%PDF-1.7 rest'
TODAY = date(2026, 12, 4)


class FileRulesTests(SimpleTestCase):
    def test_formats_detected_by_signature_and_extension_inv01(self):
        self.assertEqual(detect_format('rx.jpg', JPG).content_type, 'image/jpeg')
        self.assertEqual(detect_format('rx.jpeg', JPG).content_type, 'image/jpeg')
        self.assertEqual(detect_format('pano.png', PNG).content_type, 'image/png')
        self.assertEqual(detect_format('informe.pdf', PDF).content_type, 'application/pdf')

    def test_uppercase_extension_accepted_edge01(self):
        self.assertEqual(detect_format('RX.JPG', JPG).content_type, 'image/jpeg')
        self.assertEqual(detect_format('Informe.PDF', PDF).content_type, 'application/pdf')

    def test_signature_must_match_extension(self):
        for name, head in (('rx.jpg', PNG), ('x.pdf', b'<html>'), ('x.png', PDF)):
            with self.assertRaises(ClinicalDocumentValidationError) as ctx:
                detect_format(name, head)
            self.assertIn('file', ctx.exception.errors)

    def test_unsupported_extension_rejected(self):
        for name in ('scan.dcm', 'x.gif', 'x.html', 'sin_extension'):
            with self.assertRaises(ClinicalDocumentValidationError):
                detect_format(name, JPG)

    def test_size_limit_and_empty_inv02(self):
        self.assertEqual(validate_file('a.png', MAX_BYTES, PNG).content_type, 'image/png')
        for size in (0, MAX_BYTES + 1):
            with self.assertRaises(ClinicalDocumentValidationError) as ctx:
                validate_file('a.png', size, PNG)
            self.assertIn('file', ctx.exception.errors)

    def test_policy_exposes_formats_and_limit(self):
        data = policy()
        self.assertEqual(data['max_bytes'], 10 * 1024 * 1024)
        self.assertEqual({f['extension'] for f in data['formats']}, {'jpg', 'jpeg', 'png', 'pdf'})

    def test_clean_filename_edge02(self):
        self.assertEqual(clean_filename('C:\\fakepath\\rx\x00 1.jpg'), 'rx 1.jpg')
        self.assertEqual(clean_filename('../../etc/passwd'), 'passwd')
        self.assertEqual(clean_filename(''), 'archivo')
        long_name = clean_filename('a' * 300 + '.pdf')
        self.assertEqual(len(long_name), 255)
        self.assertTrue(long_name.endswith('.pdf'))


class MetadataRulesTests(SimpleTestCase):
    def test_valid_metadata_trimmed_inv06(self):
        meta = validate_metadata('  Panorámica  ', TODAY, ' nota ', TODAY)
        self.assertEqual((meta.title, meta.description), ('Panorámica', 'nota'))

    def test_invalid_metadata(self):
        cases = [('', TODAY, '', 'title'), ('x' * 121, TODAY, '', 'title'), ('ok', None, '', 'study_date'),
                 ('ok', date(2026, 12, 5), '', 'study_date'), ('ok', TODAY, 'x' * 1001, 'description')]
        for title, study_date, description, field in cases:
            with self.assertRaises(ClinicalDocumentValidationError) as ctx:
                validate_metadata(title, study_date, description, TODAY)
            self.assertIn(field, ctx.exception.errors)

    def test_classification(self):
        validate_classification('RADIOGRAPH', '', None)
        validate_classification('OTHER', 'encounter', 'id')
        for doc_type, link_type, link_id, field in (('X', '', None, 'doc_type'), ('OTHER', 'sale', 'id', 'link'),
                                                    ('OTHER', 'encounter', None, 'link'), ('OTHER', '', 'id', 'link')):
            with self.assertRaises(ClinicalDocumentValidationError) as ctx:
                validate_classification(doc_type, link_type, link_id)
            self.assertIn(field, ctx.exception.errors)

    def test_versions_only_move_forward_inv04_edge05(self):
        self.assertEqual(next_version(1, 1), 2)
        with self.assertRaises(ClinicalDocumentVersionConflict) as ctx:
            next_version(3, 2)
        self.assertEqual(ctx.exception.current, 3)
