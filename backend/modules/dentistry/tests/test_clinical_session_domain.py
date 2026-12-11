from datetime import datetime, timedelta, timezone
from unittest import TestCase
from uuid import uuid4

from modules.dentistry.domain.clinical_session import (
    COMPLETES, CONFIRMED, ClinicalSession, ClinicalSessionStateError, ClinicalSessionValidationError, Intervention,
    clean_surfaces, write_block_reason,
)

NOW = datetime(2026, 12, 4, 15, 0, tzinfo=timezone.utc)


def intervention(**extra) -> Intervention:
    fields = {'item_id': uuid4(), 'lineage_id': uuid4(), 'piece': 11, 'surfaces': 'V', 'procedure': 'Resina',
              'notes': 'Sin complicaciones'}
    return Intervention.new(**{**fields, **extra})


def draft(*interventions) -> ClinicalSession:
    session = ClinicalSession.new(encounter_id=uuid4(), appointment_id=uuid4(), customer_id=uuid4(),
                                  attended_at=NOW, created_by=1, created_by_name='Ana')
    session.replace_draft(attended_at=NOW, interventions=interventions or [intervention()], earliest=NOW, now=NOW)
    return session


def confirmed(*interventions) -> ClinicalSession:
    session = draft(*interventions)
    session.confirm(professional_id=uuid4(), user_id=1, user_name='Ana', now=NOW)
    return session


class ClinicalSessionDomainTests(TestCase):
    def test_draft_validates_fields_duplicates_and_dates(self):  # INV-01, INV-07
        lineage = uuid4()
        session = ClinicalSession.new(encounter_id=uuid4(), appointment_id=uuid4(), customer_id=uuid4(),
                                      attended_at=NOW, created_by=1, created_by_name='Ana')
        with self.assertRaises(ClinicalSessionValidationError) as ctx:
            session.replace_draft(attended_at=NOW + timedelta(hours=1), earliest=NOW, now=NOW, interventions=[
                intervention(lineage_id=lineage, procedure=' '), intervention(lineage_id=lineage, progress='x')])
        errors = ctx.exception.errors
        self.assertIn('attended_at', errors)
        self.assertEqual(set(errors['interventions'][0]), {'procedure', 'item_id'})
        self.assertEqual(set(errors['interventions'][1]), {'progress', 'item_id'})
        with self.assertRaises(ClinicalSessionValidationError) as old:
            session.replace_draft(attended_at=NOW - timedelta(days=2), earliest=NOW, now=NOW,
                                  interventions=[intervention()])
        self.assertIn('attended_at', old.exception.errors)

    def test_surfaces_must_belong_to_the_piece(self):  # INV-07
        self.assertEqual(clean_surfaces(11, ['v', 'M']), 'MV')
        for piece, surfaces in ((11, ['O']), (None, ['V'])):
            with self.assertRaises(ClinicalSessionValidationError):
                clean_surfaces(piece, surfaces)

    def test_confirm_needs_interventions_and_is_idempotent(self):  # INV-02, INV-03
        empty = ClinicalSession.new(encounter_id=uuid4(), appointment_id=uuid4(), customer_id=uuid4(),
                                    attended_at=NOW, created_by=1, created_by_name='Ana')
        with self.assertRaises(ClinicalSessionValidationError):
            empty.confirm(professional_id=uuid4(), user_id=1, user_name='Ana', now=NOW)
        session = draft(intervention(), intervention(progress=COMPLETES))
        professional = uuid4()
        self.assertTrue(session.confirm(professional_id=professional, user_id=7, user_name='Dr. Luis', now=NOW))
        self.assertEqual((session.status, session.professional_id, session.confirmed_by_name),
                         (CONFIRMED, professional, 'Dr. Luis'))
        self.assertFalse(session.confirm(professional_id=uuid4(), user_id=8, user_name='Otro', now=NOW))
        self.assertEqual(session.professional_id, professional)
        self.assertEqual(len(session.completing()), 1)
        with self.assertRaises(ClinicalSessionStateError) as ctx:
            session.replace_draft(attended_at=NOW, interventions=[intervention()], earliest=NOW, now=NOW)
        self.assertEqual(ctx.exception.code, 'session_confirmed')

    def test_amendment_keeps_original_and_requires_reason_and_change(self):  # INV-05
        first = intervention()
        session = confirmed(first)
        with self.assertRaises(ClinicalSessionValidationError):
            session.amend(first.id, {'notes': 'Corregido'}, '  ', author_id=2, author_name='Eva', now=NOW)
        with self.assertRaises(ClinicalSessionValidationError):
            session.amend(first.id, {'notes': 'Sin complicaciones'}, 'Error', author_id=2, author_name='Eva',
                          now=NOW)
        amendment = session.amend(first.id, {'notes': 'Corregido', 'progress': COMPLETES}, 'Error de tipeo',
                                  author_id=2, author_name='Eva', now=NOW)
        self.assertEqual((amendment.before['notes'], amendment.after['notes']), ('Sin complicaciones', 'Corregido'))
        self.assertNotIn('progress', amendment.after)
        self.assertEqual(session.intervention(first.id).notes, 'Sin complicaciones')  # original intacto
        self.assertEqual(session.current(first)['notes'], 'Corregido')
        second = session.amend(first.id, {'result': 'Bien'}, 'Faltaba', author_id=2, author_name='Eva', now=NOW)
        self.assertEqual(second.before['notes'], 'Corregido')

    def test_only_confirmed_sessions_are_amended(self):
        first = intervention()
        session = draft(first)
        with self.assertRaises(ClinicalSessionStateError):
            session.amend(first.id, {'notes': 'x'}, 'Motivo', author_id=2, author_name='Eva', now=NOW)

    def test_write_block_reason(self):
        self.assertEqual(write_block_reason(None), 'no_practitioner')
        self.assertEqual(write_block_reason({'active': False, 'has_specialty': True}), 'practitioner_inactive')
        self.assertEqual(write_block_reason({'active': True, 'has_specialty': False}), 'no_specialty')
        self.assertIsNone(write_block_reason({'active': True, 'has_specialty': True}))
