from datetime import date
from decimal import Decimal
from unittest import TestCase
from uuid import uuid4

from modules.dentistry.domain.treatment_plan import (
    CANCELLED, COMPLETED, CONFIRMED, DRAFT, IN_PROGRESS, ITEM_CANCELLED, PLANNED, SUPERSEDED, TreatmentItem,
    TreatmentPlan, TreatmentPlanStateError, TreatmentPlanValidationError, clinical_status, normalize_surfaces,
    piece_text,
)


def item(**kwargs):
    fields = dict(service_id=uuid4(), description='Resina', unit_price=Decimal('100.00'), quantity=Decimal('1.00'),
                  piece=16, surfaces='OD', phase=1, planned_sessions=1)
    fields.update(kwargs)
    return TreatmentItem.new(**fields)


def plan(items=None):
    return TreatmentPlan.create(number='PT-000001', customer_id=uuid4(), patient_name='Rosa', date=date(2026, 12, 1),
                                professional_id=uuid4(), evaluation_id=uuid4(),
                                items=items if items is not None else [item()])


class ItemRulesTests(TestCase):
    def test_general_service_without_piece_is_valid(self):  # AC-01
        created = plan([item(piece=None, surfaces='')])
        self.assertEqual(created.items[0].piece_label, '')

    def test_invalid_piece_phase_sessions_and_quantity_are_rejected(self):  # INV-03
        with self.assertRaises(TreatmentPlanValidationError) as ctx:
            plan([item(piece=99, phase=0, planned_sessions=100, quantity=Decimal('0'))])
        self.assertEqual(set(ctx.exception.errors['items'][0]), {'piece', 'phase', 'planned_sessions', 'quantity'})

    def test_surfaces_must_match_the_piece(self):
        self.assertEqual(normalize_surfaces(16, ['O', 'd', 'D']), 'DO')
        with self.assertRaises(ValueError):
            normalize_surfaces(None, ['O'])
        with self.assertRaises(ValueError):
            normalize_surfaces(11, ['O'])  # anterior: incisal, no oclusal
        with self.assertRaises(ValueError):
            normalize_surfaces(16, ['L'])  # superior: palatina, no lingual

    def test_piece_text_for_proforma_fits_the_line_limit(self):
        self.assertEqual((piece_text(None, ''), piece_text(16, ''), piece_text(16, 'MOD')), ('', '16', '16-MOD'))


class PlanLifecycleTests(TestCase):
    def test_confirm_requires_items_and_only_from_draft(self):  # INV-01/02
        empty = plan([])
        with self.assertRaises(TreatmentPlanValidationError):
            empty.confirm()
        created = plan()
        created.confirm()
        self.assertEqual(created.status, CONFIRMED)
        with self.assertRaises(TreatmentPlanStateError):
            created.confirm()
        with self.assertRaises(TreatmentPlanStateError):  # confirmado: inmutable
            created.replace_content(patient_name='x', date=date(2026, 12, 1), professional_id=uuid4(),
                                    evaluation_id=None, notes='', items=[])

    def test_professional_is_required(self):
        with self.assertRaises(TreatmentPlanValidationError):
            TreatmentPlan.create(number='PT-1', customer_id=uuid4(), patient_name='R', date=date(2026, 12, 1),
                                 professional_id=None, items=[item()])

    def test_revision_copies_items_with_same_lineage_and_locks_them(self):  # INV-04
        first = plan()
        first.confirm()
        draft = first.new_revision()
        copy = draft.items[0]
        self.assertEqual((draft.version, draft.status, copy.lineage_id), (2, DRAFT, first.items[0].lineage_id))
        self.assertNotEqual(copy.id, first.items[0].id)
        self.assertTrue(copy.inherited)
        extra = item(piece=26)
        draft.replace_content(patient_name='Rosa', date=draft.date, professional_id=draft.professional_id,
                              evaluation_id=None, notes='', items=[copy, extra])
        with self.assertRaises(TreatmentPlanStateError):  # quitar heredado
            draft.replace_content(patient_name='Rosa', date=draft.date, professional_id=draft.professional_id,
                                  evaluation_id=None, notes='', items=[extra])
        with self.assertRaises(TreatmentPlanStateError):  # editar heredado
            draft.replace_content(patient_name='Rosa', date=draft.date, professional_id=draft.professional_id,
                                  evaluation_id=None, notes='',
                                  items=[TreatmentItem(**{**copy.__dict__, 'planned_sessions': 5}), extra])
        self.assertEqual(first.items[0].planned_sessions, 1)  # la versión original no cambia

    def test_only_a_confirmed_plan_can_be_revised_or_superseded(self):
        draft = plan()
        with self.assertRaises(TreatmentPlanStateError):
            draft.new_revision()
        with self.assertRaises(TreatmentPlanStateError):
            draft.supersede()
        draft.confirm()
        draft.supersede()
        self.assertEqual(draft.status, SUPERSEDED)

    def test_cancel_requires_reason(self):  # INV-08
        created = plan()
        with self.assertRaises(TreatmentPlanValidationError):
            created.cancel('  ')
        created.cancel('El paciente desiste')
        self.assertEqual((created.status, created.cancellation_reason), (CANCELLED, 'El paciente desiste'))
        with self.assertRaises(TreatmentPlanStateError):
            created.cancel('otra vez')

    def test_link_items_only_when_confirmed(self):
        created = plan()
        with self.assertRaises(TreatmentPlanStateError):
            created.link_items({created.items[0].id: uuid4()}, 'ODO-000001')
        created.confirm()
        line = uuid4()
        created.link_items({created.items[0].id: line}, 'ODO-000001')
        self.assertEqual((created.items[0].proforma_line_lineage_id, created.proforma_number), (line, 'ODO-000001'))


class ClinicalStatusTests(TestCase):
    def test_status_is_derived_and_never_completes_by_counting_sessions(self):  # INV-08
        self.assertEqual(clinical_status(0, None, CONFIRMED), PLANNED)
        self.assertEqual(clinical_status(1, None, CONFIRMED), IN_PROGRESS)
        self.assertEqual(clinical_status(3, None, CONFIRMED), IN_PROGRESS)
        self.assertEqual(clinical_status(3, 'completed', CONFIRMED), COMPLETED)
        self.assertEqual(clinical_status(2, 'cancelled', CONFIRMED), ITEM_CANCELLED)
        self.assertEqual(clinical_status(2, None, CANCELLED), ITEM_CANCELLED)
        self.assertEqual(clinical_status(2, 'completed', CANCELLED), COMPLETED)


class ReferenceEvaluationAndSuggestionsTests(TestCase):
    def test_confirm_requires_a_reference_evaluation(self):  # INV-07 / AC-07
        draft = TreatmentPlan.create(number='PT-000002', customer_id=uuid4(), patient_name='Rosa',
                                     date=date(2026, 12, 1), professional_id=uuid4(), items=[item()])
        with self.assertRaises(TreatmentPlanValidationError) as ctx:
            draft.confirm()
        self.assertIn('evaluation_id', ctx.exception.errors)
        draft.evaluation_id = uuid4()
        draft.confirm()
        self.assertEqual(draft.status, CONFIRMED)

    def test_two_suggested_items_for_one_finding_are_rejected(self):  # INV-03
        one = item(finding_key='16|caries|OD', source='suggested', finding_id=uuid4())
        two = item(finding_key='16|caries|OD', source='suggested', finding_id=uuid4())
        with self.assertRaises(TreatmentPlanValidationError):
            plan([one, two])

    def test_removing_a_suggested_item_dismisses_its_key_and_readding_clears_it(self):  # INV-05
        suggested = item(finding_key='16|caries|OD', source='suggested', finding_id=uuid4())
        draft = plan([suggested])
        draft.replace_content(patient_name='Rosa', date=date(2026, 12, 1), professional_id=uuid4(),
                              evaluation_id=draft.evaluation_id, notes='', items=[])
        self.assertEqual(draft.dismissed_finding_keys, ('16|caries|OD',))
        draft.replace_content(patient_name='Rosa', date=date(2026, 12, 1), professional_id=uuid4(),
                              evaluation_id=draft.evaluation_id, notes='', items=[suggested])
        self.assertEqual(draft.dismissed_finding_keys, ())

    def test_apply_sync_only_on_draft_keeps_inherited_and_switches_kept_items_to_manual(self):
        mine = item(finding_key='16|caries|OD', source='suggested', adjusted=True, finding_id=uuid4())
        draft = plan([mine])
        new_eval = uuid4()
        draft.apply_sync(evaluation_id=new_eval, add=[], remove_ids=[], resolutions={mine.id: 'keep'})
        self.assertEqual((draft.evaluation_id, draft.items[0].source), (new_eval, 'manual'))
        draft.confirm()
        with self.assertRaises(TreatmentPlanStateError):
            draft.apply_sync(evaluation_id=new_eval, add=[], remove_ids=[], resolutions={})
        revision = draft.new_revision()
        inherited_id = revision.items[0].id
        revision.apply_sync(evaluation_id=new_eval, add=[], remove_ids=[inherited_id], resolutions={})
        self.assertEqual(len(revision.items), 1)  # un ítem heredado no se retira
