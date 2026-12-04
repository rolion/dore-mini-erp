"""PB-ODO-003 v2: catálogo de diagnósticos (INV-10, INV-14) y servicio resuelto en la sugerencia (INV-13)."""
from decimal import Decimal
from unittest import TestCase
from uuid import uuid4

from modules.dentistry.domain.diagnoses import (
    diagnosis_key, parse_duration, parse_price, parse_rows, parse_surfaces, validate,
)
from modules.dentistry.domain.service_defaults import (
    BASIS_CONDITION, BASIS_DIAGNOSIS, NO_DEFAULT, SERVICE_INACTIVE, STATE_ONLY, FindingRef, Rule, ServiceRef,
    compute_sync, suggest,
)


def row(piece='11', hallazgo='CAR · Caries', superficie='M · Mesial', diagnostico='Caries cavitada', servicio='Resina'):
    return {'Pieza': piece, 'Hallazgo': hallazgo, 'Superficie': superficie, 'Diagnóstico': diagnostico,
            'Servicio posible': servicio}


class ValidateTests(TestCase):  # INV-10
    def test_normalizes_text_and_surfaces(self):
        data, errors = validate(16, 'caries', ['O', 'D'], '  Caries   oclusal ', service_usable=None)
        self.assertEqual(errors, {})
        self.assertEqual((data.surfaces, data.diagnosis), ('DO', 'Caries oclusal'))
        self.assertEqual(data.key, diagnosis_key(16, 'caries', 'OD', 'CARIES OCLUSAL'))

    def test_rejects_invalid_piece_condition_and_text(self):
        _, errors = validate(19, 'nope', [], ' ', service_usable=None)
        self.assertEqual(set(errors), {'piece', 'condition', 'diagnosis'})

    def test_surfaces_must_fit_piece_and_condition_scope(self):
        self.assertIn('surfaces', validate(11, 'caries', ['O'], 'x', service_usable=None)[1])  # anterior: I, no O
        self.assertIn('surfaces', validate(36, 'caries', ['P'], 'x', service_usable=None)[1])  # inferior: L
        self.assertIn('surfaces', validate(11, 'caries', [], 'x', service_usable=None)[1])  # requiere superficie
        self.assertIn('surfaces', validate(11, 'crown', ['M'], 'x', service_usable=None)[1])  # pieza completa
        self.assertEqual(validate(11, 'fracture', [], 'x', service_usable=None)[1], {})  # either

    def test_service_must_be_usable(self):
        self.assertIn('service_id', validate(11, 'crown', [], 'x', service_usable=False)[1])
        self.assertEqual(validate(11, 'crown', [], 'x', service_usable=True)[1], {})


class ParseRowsTests(TestCase):  # INV-14
    def test_surface_variants(self):
        self.assertEqual(parse_surfaces('M · Mesial'), ['M'])
        self.assertEqual(parse_surfaces('D + O · Distal y oclusal'), ['D', 'O'])
        self.assertEqual(parse_surfaces('V · Vestibular, zona cervical'), ['V'])
        for text in ('Toda la pieza', 'No aplica', 'No registrada', ''):
            self.assertEqual(parse_surfaces(text), [])

    def test_reads_valid_rows_and_reports_skipped(self):
        valid, skipped = parse_rows([
            row(),
            row(piece='16', superficie='D + O · Distal y oclusal', diagnostico='Caries DO', servicio='—'),
            row(hallazgo='AUS · Ausente', superficie='No aplica', diagnostico='Ausente', servicio='Evaluación'),
            row(hallazgo='S/E · Sin evaluar', superficie='No registrada', diagnostico='Pendiente', servicio='—'),
            row(piece='x'),
            row(superficie='O · Oclusal'),  # pieza anterior sin oclusal
        ])
        self.assertEqual([(r.row, r.data.piece, r.data.condition, r.data.surfaces, r.service_name) for r in valid], [
            (2, 11, 'caries', 'M', 'Resina'), (3, 16, 'caries', 'DO', ''), (4, 11, 'missing', '', 'Evaluación')])
        self.assertEqual([s['row'] for s in skipped], [5, 6, 7])
        self.assertIn('S/E', skipped[0]['reason'])


class OptionalServiceColumnsTests(TestCase):  # INV-15
    def test_price_and_duration(self):
        self.assertEqual([parse_price(t) for t in ('100', '80,5', '12.34', '', 'abc', '-1', '1.234')],
                         [Decimal('100.00'), Decimal('80.50'), Decimal('12.34'), None, None, None, None])
        self.assertEqual([parse_duration(t) for t in ('30', '0', '', '1.5')], [30, None, None, None])

    def test_rows_carry_service_data_only_when_there_is_a_service(self):
        extra = {'Especialidad odontológica': ' Operatoria  dental ', 'precio_servicio': '100', 'duracion': '30'}
        with_service = dict(row(), **extra)
        without = dict(row(servicio='—'), **{'precio_servicio': '100', 'duracion': '30'})
        valid, _ = parse_rows([with_service, without, row(diagnostico='Otra')])
        self.assertEqual([(r.specialty, r.price, r.duration) for r in valid],
                         [('Operatoria dental', Decimal('100.00'), 30), ('', None, None), ('', None, None)])

    def test_long_specialty_is_cut_to_150_characters(self):
        long_name = 'Especialidad ' + 'x' * 200
        valid, _ = parse_rows([dict(row(), **{'Especialidad odontológica': long_name})])
        self.assertEqual(valid[0].specialty, long_name[:150])


class ResolvedServiceTests(TestCase):  # INV-13
    def setUp(self):
        self.resina = ServiceRef(uuid4(), 'Resina', Decimal('120'))
        self.sellado = ServiceRef(uuid4(), 'Sellado', Decimal('80'))
        self.protesis = ServiceRef(uuid4(), 'Prótesis', Decimal('900'))
        self.inactive = ServiceRef(uuid4(), 'Viejo', Decimal('10'), active=False)
        self.services = {s.id: s for s in (self.resina, self.sellado, self.protesis, self.inactive)}
        self.rules = {'caries': Rule('caries', self.resina.id, (self.sellado.id,))}

    def finding(self, piece, condition, surfaces='', diagnosis=''):
        return FindingRef(uuid4(), piece, condition, surfaces, diagnosis)

    def test_diagnosis_service_comes_first_even_for_state_conditions(self):
        caries = self.finding(16, 'caries', 'O', 'Caries  de fosas')
        missing = self.finding(26, 'missing', '', 'Ausente por extracción')
        diagnoses = {diagnosis_key(16, 'caries', 'O', 'caries de fosas'): self.sellado.id,
                     diagnosis_key(26, 'missing', '', 'ausente por extracción'): self.protesis.id}
        found, unplanned = suggest([caries, missing], self.rules, self.services, diagnoses)
        self.assertEqual([(s.finding, s.service) for s in found], [(caries, self.sellado), (missing, self.protesis)])
        self.assertEqual(found[0].alternatives, (self.resina,))  # la regla de la condición queda como alternativa
        self.assertEqual([s.basis for s in found], [BASIS_DIAGNOSIS, BASIS_DIAGNOSIS])
        self.assertEqual(unplanned, [])

    def test_falls_back_to_condition_rule(self):
        unknown = self.finding(16, 'caries', 'O', 'Otro texto')
        inactive = self.finding(17, 'caries', 'O', 'Con servicio inactivo')
        missing = self.finding(26, 'missing')
        filling = self.finding(27, 'filling', 'O')
        diagnoses = {diagnosis_key(17, 'caries', 'O', 'con servicio inactivo'): self.inactive.id}
        found, unplanned = suggest([unknown, inactive, missing, filling], self.rules, self.services, diagnoses)
        self.assertEqual([s.service for s in found], [self.resina, self.resina])
        self.assertEqual([s.basis for s in found], [BASIS_CONDITION, BASIS_CONDITION])
        self.assertEqual([u.reason for u in unplanned], [STATE_ONLY, NO_DEFAULT])
        self.assertNotEqual(SERVICE_INACTIVE, NO_DEFAULT)

    def test_sync_uses_the_same_resolution(self):
        missing = self.finding(26, 'missing', '', 'Ausente')
        outcome = compute_sync([], [missing], self.rules, self.services, (),
                               {diagnosis_key(26, 'missing', '', 'ausente'): self.protesis.id})
        self.assertEqual([s.service for s in outcome.add], [self.protesis])
