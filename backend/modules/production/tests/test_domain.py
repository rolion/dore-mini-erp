from decimal import Decimal
from uuid import uuid4

from django.test import SimpleTestCase

from modules.production.domain.recipe import (
    Recipe, RecipeIngredient, RecipeValidationError, ingredient_cost, recipe_cost_lines, recipe_cost_total)

RESULT = uuid4()
FLOUR = uuid4()
UNIT = uuid4()


def line(product=FLOUR, quantity='2', unit=UNIT):
    return RecipeIngredient(product, unit, quantity)


def build(**changes):
    values = {'name': ' Queso ', 'result_product_id': RESULT, 'yield_quantity': '24', 'ingredients': [line()]}
    values.update(changes)
    return Recipe.create(**values)


class RecipeDomainTests(SimpleTestCase):
    def test_valid_recipe_is_normalized_and_active(self):  # AC-01, INV-01, INV-06
        recipe = build()
        self.assertEqual((recipe.name, recipe.yield_quantity, recipe.active), ('Queso', Decimal('24.0000'), True))
        self.assertEqual(recipe.ingredients[0].quantity, Decimal('2.0000'))

    def test_name_required_and_limited(self):  # INV-01
        for name in ('', '   ', None, 'x' * 151):
            with self.subTest(name=name), self.assertRaises(RecipeValidationError) as ctx:
                build(name=name)
            self.assertIn('name', ctx.exception.errors)

    def test_yield_and_quantities_must_be_positive_decimals(self):  # INV-03, INV-04, EDGE-02
        for bad in ('0', '-1', 'abc', 1.5, True, '1.00001', '', None):
            with self.subTest(yield_quantity=bad), self.assertRaises(RecipeValidationError) as ctx:
                build(yield_quantity=bad)
            self.assertIn('yield_quantity', ctx.exception.errors)
            with self.subTest(quantity=bad), self.assertRaises(RecipeValidationError) as ctx:
                build(ingredients=[line(quantity=bad)])
            self.assertIn('quantity', ctx.exception.errors['ingredients'][0])

    def test_requires_at_least_one_ingredient(self):  # INV-05
        with self.assertRaises(RecipeValidationError) as ctx:
            build(ingredients=[])
        self.assertEqual(ctx.exception.errors['ingredients'], ['Agrega al menos un ingrediente.'])

    def test_repeated_ingredient_and_result_as_ingredient(self):  # INV-05
        with self.assertRaises(RecipeValidationError) as ctx:
            build(ingredients=[line(), line(), line(product=RESULT)])
        errors = ctx.exception.errors['ingredients']
        self.assertEqual(errors[0], {})
        self.assertIn('product_id', errors[1])
        self.assertIn('product_id', errors[2])

    def test_activate_and_deactivate_are_idempotent(self):  # AC-06, INV-06
        recipe = build()
        recipe.deactivate()
        recipe.deactivate()
        self.assertFalse(recipe.active)
        recipe.activate()
        recipe.activate()
        self.assertTrue(recipe.active)

    def test_redefine_keeps_identity_and_state(self):  # AC-05
        recipe = build()
        recipe.deactivate()
        changed = recipe.redefined(name='Otro', result_product_id=RESULT, yield_quantity='12',
                                   ingredients=[line(quantity='1.5')])
        self.assertEqual((changed.id, changed.active, changed.name), (recipe.id, False, 'Otro'))
        self.assertEqual(changed.ingredients[0].quantity, Decimal('1.5000'))


class RecipeCostDomainTests(SimpleTestCase):
    """INV-12: costo de ingredientes al promedio vigente."""

    OTHER = uuid4()

    def two_lines(self):
        return build(ingredients=[line(FLOUR, '1.5'), line(self.OTHER, '2')])

    def test_partial_cost_rounds_half_up_to_two_decimals(self):
        self.assertEqual(ingredient_cost(Decimal('0.675'), Decimal('28')), Decimal('18.90'))
        self.assertEqual(ingredient_cost(Decimal('0.3333'), Decimal('1.5')), Decimal('0.50'))
        self.assertEqual(ingredient_cost(Decimal('1'), Decimal('0.005')), Decimal('0.01'))

    def test_lines_use_average_and_total_is_their_sum(self):
        lines = recipe_cost_lines(self.two_lines(), {FLOUR: UNIT, self.OTHER: UNIT},
                                  {FLOUR: Decimal('28'), self.OTHER: Decimal('5.123')})
        self.assertEqual([(c.unit_cost, c.total_cost) for c in lines],
                         [(Decimal('28'), Decimal('42.00')), (Decimal('5.123'), Decimal('10.25'))])
        self.assertEqual(recipe_cost_total(lines), Decimal('52.25'))

    def test_a_line_without_average_unit_match_or_product_has_no_cost_and_no_total(self):
        recipe = self.two_lines()
        units = {FLOUR: UNIT, self.OTHER: UNIT}
        cases = {
            'sin promedio': (units, {FLOUR: Decimal('28')}),
            'unidad distinta': ({FLOUR: UNIT, self.OTHER: uuid4()}, {FLOUR: Decimal('28'), self.OTHER: Decimal('5')}),
            'producto ausente': ({FLOUR: UNIT}, {FLOUR: Decimal('28'), self.OTHER: Decimal('5')}),
        }
        for name, (product_units, averages) in cases.items():
            with self.subTest(name):
                lines = recipe_cost_lines(recipe, product_units, averages)
                self.assertIsNotNone(lines[0])
                self.assertIsNone(lines[1])
                self.assertIsNone(recipe_cost_total(lines))

    def test_total_of_nothing_is_empty(self):
        self.assertIsNone(recipe_cost_total([]))
