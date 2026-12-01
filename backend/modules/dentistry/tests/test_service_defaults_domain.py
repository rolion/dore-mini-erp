from decimal import Decimal
from unittest import TestCase
from uuid import uuid4

from modules.dentistry.domain.service_defaults import (
    FindingRef, Rule, ServiceRef, compute_sync, finding_key, suggest, validate_rules,
)
from modules.dentistry.domain.treatment_plan import TreatmentItem


def service(name='Resina', active=True):
    return ServiceRef(uuid4(), name, Decimal('120.00'), active)


def finding(piece=16, condition='caries', surfaces='OD'):
    return FindingRef(uuid4(), piece, condition, surfaces)


def item(finding_ref, svc, **kw):
    fields = dict(service_id=svc.id, description=svc.name, unit_price=svc.price, quantity=Decimal('1.00'),
                  piece=finding_ref.piece, surfaces=finding_ref.surfaces, finding_id=finding_ref.id,
                  finding_key=finding_ref.key, source='suggested')
    fields.update(kw)
    return TreatmentItem.new(**fields)


class RuleValidationTests(TestCase):  # INV-01
    def test_valid_rule_and_empty_default_with_alternatives(self):
        a, b = service('A'), service('B')
        refs = {a.id: a, b.id: b}
        self.assertEqual(validate_rules([Rule('caries', a.id, (b.id,)), Rule('crown', None, (b.id,))], refs), [{}, {}])

    def test_rejects_unknown_state_repeated_and_unusable_services(self):
        a, off = service('A'), service('Off', active=False)
        refs = {a.id: a, off.id: off}
        errors = validate_rules([
            Rule('nope', a.id), Rule('healthy', a.id), Rule('caries', a.id), Rule('caries', a.id),
            Rule('crown', off.id), Rule('filling', a.id, (a.id,)), Rule('implant', a.id, (uuid4(),)),
            Rule('fracture', None, tuple(uuid4() for _ in range(11)))], refs)
        self.assertIn('condition', errors[0])
        self.assertIn('condition', errors[1])
        self.assertEqual(errors[2], {})
        self.assertIn('condition', errors[3])
        self.assertIn('default_service_id', errors[4])
        self.assertIn('alternative_service_ids', errors[5])
        self.assertIn('alternative_service_ids', errors[6])
        self.assertIn('alternative_service_ids', errors[7])


class SuggestionTests(TestCase):
    def test_one_item_per_finding_and_unplanned_reasons(self):  # INV-02
        a, off = service('Resina'), service('Vieja', active=False)
        rules = {'caries': Rule('caries', a.id), 'crown': Rule('crown', off.id)}
        refs = {a.id: a, off.id: off}
        findings = [finding(16), finding(26), finding(36, 'crown', ''), finding(46, 'filling', 'O'),
                    finding(11, 'healthy', ''), finding(12, 'missing', '')]
        suggestions, unplanned = suggest(findings, rules, refs)
        self.assertEqual([s.finding.piece for s in suggestions], [16, 26])
        self.assertEqual({u.finding.piece: u.reason for u in unplanned},
                         {36: 'service_inactive', 46: 'no_default', 11: 'state_only', 12: 'state_only'})

    def test_finding_key_ignores_surface_order(self):
        self.assertEqual(finding_key(16, 'caries', 'DO'), finding_key(16, 'caries', 'OD'))


class SyncTests(TestCase):
    def setUp(self):
        self.svc = service()
        self.rules = {'caries': Rule('caries', self.svc.id)}
        self.refs = {self.svc.id: self.svc}

    def sync(self, items, findings, dismissed=()):
        return compute_sync(items, findings, self.rules, self.refs, dismissed)

    def test_adds_new_findings_and_is_idempotent(self):  # INV-06
        f16, f26 = finding(16), finding(26)
        result = self.sync([item(f16, self.svc)], [f16, f26])
        self.assertEqual([s.finding.piece for s in result.add], [26])
        again = self.sync([item(f16, self.svc), item(f26, self.svc)], [f16, f26])
        self.assertFalse(again.changed)

    def test_dismissed_keys_are_not_proposed_again(self):  # INV-05
        f16 = finding(16)
        self.assertEqual(self.sync([], [f16], dismissed=[f16.key]).add, ())

    def test_removed_finding_removes_untouched_item_and_reviews_adjusted_one(self):
        f16, f26 = finding(16), finding(26)
        untouched, adjusted = item(f16, self.svc), item(f26, self.svc, adjusted=True)
        result = self.sync([untouched, adjusted], [])
        self.assertEqual(result.remove, (untouched,))
        self.assertEqual(result.review, ((adjusted, 'finding_removed'),))

    def test_changed_surfaces_is_removed_plus_new_and_inherited_items_are_never_touched(self):
        old, new = finding(16, surfaces='O'), finding(16, surfaces='OD')
        mine = item(old, self.svc)
        inherited = TreatmentItem(uuid4(), uuid4(), self.svc.id, 'Resina', self.svc.price, Decimal('1.00'),
                                  finding_key=finding(26).key, source='suggested')
        result = self.sync([mine, inherited], [new])
        self.assertEqual(result.remove, (mine,))
        self.assertEqual([s.finding.surfaces for s in result.add], ['OD'])
        self.assertNotIn(inherited, result.remove)
