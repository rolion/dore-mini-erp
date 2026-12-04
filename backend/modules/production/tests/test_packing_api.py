from decimal import Decimal
from uuid import uuid4

from django.utils import timezone
from rest_framework.test import APITestCase

from modules.accounts.testing import authenticate, make_admin, make_company
from modules.catalog.infrastructure.django.models import ProductModel
from modules.costing import services as costing_services
from modules.costing.domain.valuation import ValuationAdoption, parse_lines
from modules.costing.infrastructure.django.repositories import DjangoAdoptionRepository
from modules.inventory import services as inventory_services
from modules.inventory.infrastructure.django.models import StockMovementModel
from modules.modularity.infrastructure.django.models import CompanyModuleModel
from modules.production.infrastructure.django.models import PackingModel, ProductionOrderModel

from . import test_order_api as base

URL = base.URL


class OrderPackApiTests(APITestCase):
    """Empaque de packs de 6 (TASK-empacar-bolsas-de-6-venta-detalle). Reutiliza los ayudantes de `OrderApiTests`
    sin heredar sus pruebas."""

    setUp = base.OrderApiTests.setUp
    enable = base.OrderApiTests.enable
    product = base.OrderApiTests.product
    payload = base.OrderApiTests.payload
    create = base.OrderApiTests.create
    order_payload = base.OrderApiTests.order_payload
    make_order = base.OrderApiTests.make_order
    prepare_stock = base.OrderApiTests.prepare_stock
    started_order = base.OrderApiTests.started_order
    refrigerate_payload = base.OrderApiTests.refrigerate_payload
    refrigerate = base.OrderApiTests.refrigerate

    def ready(self, bags='10'):
        """Orden lista para empacar con 118 cuñapés liberados, 10 bolsas y un producto pack."""
        self.prepare_stock()
        self.pack_product = self.product('Pack x6', self.unit)
        self.bag = self.product('Bolsa', self.unit)
        ProductModel.objects.filter(pk__in=[self.pack_product.pk, self.bag.pk]).update(tracks_stock=True)
        inventory_services.record_movement(
            self.company.id, product_id=self.bag.id, warehouse_id=self.warehouse.id, kind='in',
            quantity=Decimal(bags), user_id=self.user.id, user_name='prod-admin', reference='Seed')
        order = self.started_order()
        self.assertEqual(self.refrigerate(order).status_code, 200)
        ProductionOrderModel.objects.filter(pk=order['id']).update(
            entered_at=timezone.now() - timezone.timedelta(hours=13))
        self.assertEqual(self.client.post(f"{URL}{order['id']}/release/").status_code, 200)
        return order

    def add_label(self, quantity='10'):
        """Producto etiqueta con stock en el almacén de la orden."""
        self.label = self.product('Etiqueta', self.unit)
        ProductModel.objects.filter(pk=self.label.pk).update(tracks_stock=True)
        inventory_services.record_movement(
            self.company.id, product_id=self.label.id, warehouse_id=self.warehouse.id, kind='in',
            quantity=Decimal(quantity), user_id=self.user.id, user_name='prod-admin', reference='Seed etiquetas')

    def body(self, packs=6, **changes):
        body = {'request_id': str(uuid4()), 'packs': packs, 'pack_product_id': str(self.pack_product.id),
                'bag_product_id': str(self.bag.id)}
        body.update(changes)
        return body

    def pack(self, order, body=None):
        return self.client.post(f"{URL}{order['id']}/pack/", body or self.body(), format='json')

    def balances(self, order):
        lot = inventory_services.get_lot(self.company.id, self.client.get(f"{URL}{order['id']}/").json()['lot']['id'])
        warehouse = self.warehouse.id
        unlotted = inventory_services.get_balances(
            self.company.id, warehouse, [self.bag.id, self.pack_product.id], unlotted=True)
        return lot.available_quantity, unlotted[self.bag.id], unlotted[self.pack_product.id]

    def movements(self):
        return StockMovementModel.objects.filter(company_id=self.company.id).count()

    def test_pack_moves_stock_from_lot_and_bags_into_packs(self):  # AC-01, INV-02
        order = self.ready()
        response = self.pack(order)
        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(self.balances(order), (Decimal('82'), Decimal('4'), Decimal('6')))
        packing = response.json()['packing']
        self.assertEqual(packing['bulk_available'], '82.0000')
        self.assertEqual([(p['number'], p['packs'], p['bulk_quantity'], p['bags_quantity'], p['lot']['code'])
                          for p in packing['packings']], [(1, 6, '36.0000', '6.0000', response.json()['lot']['code'])])
        self.assertEqual(StockMovementModel.objects.filter(
            source_type='production_packing', source_id=packing['packings'][0]['id']).count(), 3)

    def test_shortage_lists_everything_and_changes_nothing(self):  # AC-02, INV-04
        order = self.ready(bags='2')
        before, count = (self.balances(order), self.movements()), PackingModel.objects.count()
        response = self.pack(order, self.body(packs=20))  # 120 cuñapés (hay 118) y 20 bolsas (hay 2)
        self.assertEqual(response.status_code, 409, response.content)
        self.assertEqual(response.json()['code'], 'insufficient_stock')
        self.assertEqual({s['product_name']: (s['requested'], s['available'], s['missing'])
                          for s in response.json()['shortages']},
                         {'Cuñapé a granel': ('120.0000', '118.0000', '2.0000'),
                          'Bolsa': ('20.0000', '2.0000', '18.0000')})
        self.assertEqual(((self.balances(order), self.movements()), PackingModel.objects.count()), (before, count))

    def test_retry_with_same_request_id_does_not_duplicate(self):  # AC-03, INV-05, EDGE-01
        order = self.ready()
        body = self.body()
        first = self.pack(order, body)
        moves = self.movements()
        again = self.pack(order, body)
        self.assertEqual((first.status_code, again.status_code), (201, 200))
        self.assertEqual((self.movements(), PackingModel.objects.count()), (moves, 1))
        self.assertEqual(again.json()['packing']['packings'], first.json()['packing']['packings'])

    def test_several_batches_show_history_and_remaining_bulk(self):  # AC-04
        order = self.ready()
        self.assertEqual(self.pack(order, self.body(packs=2)).status_code, 201)
        response = self.pack(order, self.body(packs=3))
        self.assertEqual(response.status_code, 201, response.content)
        detail = self.client.get(f"{URL}{order['id']}/").json()['packing']
        self.assertEqual((detail['bulk_available'], [p['number'] for p in detail['packings']],
                          [p['packs'] for p in detail['packings']]), ('88.0000', [1, 2], [2, 3]))
        self.assertEqual(self.balances(order), (Decimal('88'), Decimal('5'), Decimal('5')))

    def test_pack_cost_uses_average_cost(self):  # AC-05, INV-07
        order_cost = self.ready()
        CompanyModuleModel.objects.create(company_id=self.company.id, module_key='costing')
        lines = parse_lines([
            {'product_id': self.cheese.id, 'reconciled_quantity': '20', 'total_value': '200.00',
             'declared_zero': False, 'source': None},
            {'product_id': self.flour.id, 'reconciled_quantity': '30', 'total_value': '60.00',
             'declared_zero': False, 'source': None},
            {'product_id': self.result.id, 'reconciled_quantity': '118', 'total_value': '118.00',
             'declared_zero': False, 'source': None},
            {'product_id': self.bag.id, 'reconciled_quantity': '10', 'total_value': '5.00',
             'declared_zero': False, 'source': None}])
        DjangoAdoptionRepository(self.company.id).save(
            ValuationAdoption.adopt(uuid4(), timezone.now(), None, 'ana', lines))
        response = self.pack(order_cost)  # 36 × 1.00 + 6 × 0.50 = 39.00 → 6.50 por pack
        self.assertEqual(response.status_code, 201, response.content)
        packing = response.json()['packing']['packings'][0]
        self.assertEqual((packing['cost_total'], packing['unit_cost']), ('39.00', '6.500000'))
        self.assertEqual(costing_services.get_average_costs(self.company.id, [self.pack_product.id]),
                         {self.pack_product.id: Decimal('6.500000')})

    def test_pack_without_costing_keeps_cost_empty(self):  # AC-05, INV-07
        packing = self.pack(self.ready()).json()['packing']['packings'][0]
        self.assertEqual((packing['cost_total'], packing['unit_cost']), (None, None))

    def test_pack_requires_a_ready_order_and_isolation(self):  # AC-06, INV-01
        order = self.ready()
        other_order = self.started_order()
        self.assertEqual(self.pack(other_order).status_code, 409)
        self.assertIsNone(self.client.get(f"{URL}{other_order['id']}/").json()['packing'])
        other = make_company('Producción B')
        authenticate(self.client, make_admin(other, username='other-admin'))
        self.assertEqual(self.pack(order).status_code, 403)  # módulo no habilitado
        self.enable(other)
        self.assertEqual(self.pack(order).status_code, 404)

    def test_invalid_input_is_rejected_by_field(self):  # AC-07, INV-03
        order = self.ready()
        untracked = self.product('Sin stock', self.unit)
        inactive = self.product('Inactivo', self.unit)
        ProductModel.objects.filter(pk=inactive.pk).update(active=False, tracks_stock=True)
        cases = [
            ('packs', self.body(packs=0)), ('packs', self.body(packs=2.5)), ('packs', self.body(packs='x')),
            ('packs', self.body(packs=None)),
            ('pack_product_id', self.body(pack_product_id=str(uuid4()))),
            ('pack_product_id', self.body(pack_product_id=str(inactive.id))),
            ('pack_product_id', self.body(pack_product_id=str(self.result.id))),
            ('pack_product_id', self.body(pack_product_id=str(untracked.id))),
            ('bag_product_id', self.body(bag_product_id=str(self.pack_product.id))),
            ('request_id', self.body(request_id='no-uuid')),
        ]
        moves = self.movements()
        for field, body in cases:
            with self.subTest(field=field, body=body):
                response = self.pack(order, body)
                self.assertEqual(response.status_code, 400, response.content)
                self.assertIn(field, response.json())
        self.assertEqual((self.movements(), PackingModel.objects.count()), (moves, 0))

    def test_label_is_consumed_when_chosen(self):  # AC-09, INV-08
        order = self.ready()
        self.add_label('10')
        response = self.pack(order, self.body(label_product_id=str(self.label.id)))
        self.assertEqual(response.status_code, 201, response.content)
        packing = response.json()['packing']['packings'][0]
        self.assertEqual((packing['label_product']['name'], packing['labels_quantity']), ('Etiqueta', '6.0000'))
        unlotted = inventory_services.get_balances(
            self.company.id, self.warehouse.id, [self.label.id, self.bag.id], unlotted=True)
        self.assertEqual((unlotted[self.label.id], unlotted[self.bag.id]), (Decimal('4'), Decimal('4')))
        self.assertEqual(StockMovementModel.objects.filter(
            source_type='production_packing', source_id=packing['id']).count(), 4)

    def test_without_label_nothing_is_consumed_for_it(self):  # AC-09
        order = self.ready()
        self.add_label('10')
        packing = self.pack(order).json()['packing']['packings'][0]
        self.assertEqual((packing['label_product'], packing['labels_quantity']), (None, '0.0000'))
        self.assertEqual(inventory_services.get_balances(
            self.company.id, self.warehouse.id, [self.label.id], unlotted=True)[self.label.id], Decimal('10'))

    def test_missing_labels_are_listed_with_the_other_shortages(self):  # AC-09, INV-04
        order = self.ready(bags='2')
        self.add_label('1')
        before, count = (self.balances(order), self.movements()), PackingModel.objects.count()
        response = self.pack(order, self.body(packs=5, label_product_id=str(self.label.id)))
        self.assertEqual(response.status_code, 409, response.content)
        self.assertEqual({s['product_name']: (s['requested'], s['available'], s['missing'])
                          for s in response.json()['shortages']},
                         {'Bolsa': ('5.0000', '2.0000', '3.0000'), 'Etiqueta': ('5.0000', '1.0000', '4.0000')})
        self.assertEqual(((self.balances(order), self.movements()), PackingModel.objects.count()), (before, count))

    def test_invalid_label_is_rejected(self):  # AC-09, INV-08
        order = self.ready()
        untracked = self.product('Etiqueta sin stock', self.unit)
        for label_id in (str(uuid4()), str(untracked.id), str(self.bag.id), str(self.pack_product.id)):
            with self.subTest(label=label_id):
                response = self.pack(order, self.body(label_product_id=label_id))
                self.assertEqual(response.status_code, 400, response.content)
                self.assertIn('label_product_id', response.json())
        self.assertEqual(PackingModel.objects.count(), 0)

    def test_label_cost_is_part_of_the_pack_cost(self):  # AC-09, INV-07
        order = self.ready()
        self.add_label('20')
        CompanyModuleModel.objects.create(company_id=self.company.id, module_key='costing')
        lines = parse_lines([
            {'product_id': self.cheese.id, 'reconciled_quantity': '20', 'total_value': '200.00',
             'declared_zero': False, 'source': None},
            {'product_id': self.flour.id, 'reconciled_quantity': '30', 'total_value': '60.00',
             'declared_zero': False, 'source': None},
            {'product_id': self.result.id, 'reconciled_quantity': '118', 'total_value': '118.00',
             'declared_zero': False, 'source': None},
            {'product_id': self.bag.id, 'reconciled_quantity': '10', 'total_value': '5.00',
             'declared_zero': False, 'source': None},
            {'product_id': self.label.id, 'reconciled_quantity': '20', 'total_value': '2.00',
             'declared_zero': False, 'source': None}])
        DjangoAdoptionRepository(self.company.id).save(
            ValuationAdoption.adopt(uuid4(), timezone.now(), None, 'ana', lines))
        response = self.pack(order, self.body(label_product_id=str(self.label.id)))  # 36 + 3.00 + 0.60 = 39.60
        self.assertEqual(response.status_code, 201, response.content)
        packing = response.json()['packing']['packings'][0]
        self.assertEqual((packing['cost_total'], packing['unit_cost']), ('39.60', '6.600000'))

    def add_roll(self, meters='15'):
        """Rollo de bolsa que se lleva en metros (unidad fraccionable)."""
        self.roll = self.product('Bolsa 20cm Ancho', self.kilo)
        ProductModel.objects.filter(pk=self.roll.pk).update(tracks_stock=True)
        inventory_services.record_movement(
            self.company.id, product_id=self.roll.id, warehouse_id=self.warehouse.id, kind='in',
            quantity=Decimal(meters), user_id=self.user.id, user_name='prod-admin', reference='Seed rollo')

    def test_bag_length_per_pack_is_consumed_from_the_roll(self):  # AC-10, INV-02
        order = self.ready()
        self.add_roll('15')
        body = self.body(bag_product_id=str(self.roll.id), bag_per_pack='0.17')
        response = self.pack(order, body)
        self.assertEqual(response.status_code, 201, response.content)
        packing = response.json()['packing']['packings'][0]
        self.assertEqual((packing['bag_per_pack'], packing['bags_quantity']), ('0.1700', '1.0200'))
        self.assertEqual(inventory_services.get_balances(
            self.company.id, self.warehouse.id, [self.roll.id], unlotted=True)[self.roll.id], Decimal('13.98'))
        self.assertEqual(response.json()['packing']['suggested_bag_per_pack'], '0.1700')

    def test_roll_shortage_uses_the_scaled_quantity(self):  # AC-10, INV-04
        order = self.ready()
        self.add_roll('1')
        response = self.pack(order, self.body(bag_product_id=str(self.roll.id), bag_per_pack='0.17'))
        self.assertEqual(response.status_code, 409, response.content)
        self.assertEqual([(s['product_name'], s['requested'], s['available'], s['missing'])
                          for s in response.json()['shortages']], [('Bolsa 20cm Ancho', '1.0200', '1.0000', '0.0200')])

    def test_invalid_bag_length_is_rejected(self):  # AC-10
        order = self.ready()
        for bad in (0, -0.5, 'x', 0.12345, True):
            with self.subTest(bad=bad):
                response = self.pack(order, self.body(bag_per_pack=bad))
                self.assertEqual(response.status_code, 400, response.content)
                self.assertIn('bag_per_pack', response.json())
        self.assertEqual(PackingModel.objects.count(), 0)

    def test_history_products_carry_their_unit(self):  # UI-01
        order = self.ready()
        self.add_roll('15')
        self.add_label('10')
        body = self.body(bag_product_id=str(self.roll.id), bag_per_pack='0.17', label_product_id=str(self.label.id))
        self.assertEqual(self.pack(order, body).status_code, 201)
        entry = self.client.get(f"{URL}{order['id']}/").json()['packing']['packings'][0]
        self.assertEqual((entry['pack_product']['unit'], entry['bag_product']['unit'], entry['label_product']['unit']),
                         ('u', 'kg', 'u'))


class OrderRecostApiTests(APITestCase):
    """Recalcular el costo de una orden refrigerada sin costo y de sus empaques (promedio vigente)."""

    setUp = OrderPackApiTests.setUp
    enable = OrderPackApiTests.enable
    product = OrderPackApiTests.product
    payload = OrderPackApiTests.payload
    create = OrderPackApiTests.create
    order_payload = OrderPackApiTests.order_payload
    make_order = OrderPackApiTests.make_order
    prepare_stock = OrderPackApiTests.prepare_stock
    started_order = OrderPackApiTests.started_order
    refrigerate_payload = OrderPackApiTests.refrigerate_payload
    refrigerate = OrderPackApiTests.refrigerate
    ready = OrderPackApiTests.ready
    body = OrderPackApiTests.body
    pack = OrderPackApiTests.pack

    def adopt(self, *, skip=(), result=('118', '118.00')):
        CompanyModuleModel.objects.get_or_create(company_id=self.company.id, module_key='costing')
        rows = {self.cheese: ('20', '200.00'), self.flour: ('30', '60.00'), self.result: result,
                self.bag: ('10', '5.00')}
        lines = parse_lines([
            {'product_id': product.id, 'reconciled_quantity': qty, 'total_value': value, 'declared_zero': False,
             'source': None} for product, (qty, value) in rows.items() if product not in skip])
        DjangoAdoptionRepository(self.company.id).save(
            ValuationAdoption.adopt(uuid4(), timezone.now(), None, 'ana', lines))

    def detail(self, order):
        return self.client.get(f"{URL}{order['id']}/").json()

    def recost(self, order):
        return self.client.post(f"{URL}{order['id']}/recost/")

    def test_recost_fills_order_and_existing_packings(self):
        order = self.ready()
        self.assertEqual(self.pack(order).status_code, 201)
        before = self.detail(order)
        self.assertEqual((before['cost_total'], before['can_recost']), (None, False))  # sin Costeo no se ofrece
        self.assertEqual([(l['unit_cost'], l['total_cost']) for l in before['ingredients']], [(None, None)] * 2)
        self.adopt()
        self.assertTrue(self.detail(order)['can_recost'])
        response = self.recost(order)
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertIsNotNone(body['cost_total'])
        self.assertEqual(sum(Decimal(line['total_cost']) for line in body['ingredients']), Decimal(body['cost_total']))
        for line in body['ingredients']:
            self.assertIsNotNone(line['unit_cost'])
        self.assertIsNotNone(body['packing']['packings'][0]['cost_total'])
        self.assertIsNotNone(body['packing']['packings'][0]['unit_cost'])
        self.assertFalse(body['can_recost'])

    def test_recost_is_idempotent(self):
        order = self.ready()
        self.assertEqual(self.pack(order).status_code, 201)
        self.adopt()
        first = self.recost(order).json()
        average = costing_services.get_average_costs(self.company.id, [self.result.id, self.pack_product.id])
        again = self.recost(order)
        self.assertEqual(again.status_code, 200)
        self.assertEqual((again.json()['cost_total'], again.json()['packing']['packings']),
                         (first['cost_total'], first['packing']['packings']))
        self.assertEqual(costing_services.get_average_costs(
            self.company.id, [self.result.id, self.pack_product.id]), average)

    def test_recost_without_cost_for_an_ingredient_changes_nothing(self):
        order = self.ready()
        self.assertEqual(self.pack(order).status_code, 201)
        self.adopt(skip=(self.flour,))
        blocked = self.detail(order)  # sin promedio de un insumo no se puede recalcular y se explica por qué
        self.assertEqual((blocked['can_recost'], blocked['recost_blocker']), (False, 'missing_average'))
        response = self.recost(order)
        self.assertEqual(response.status_code, 409, response.content)
        self.assertEqual(response.json()['code'], 'cost_unavailable')
        body = self.detail(order)
        self.assertEqual((body['cost_total'], body['packing']['packings'][0]['cost_total']), (None, None))

    def test_recost_requires_a_lot_and_isolation(self):
        self.prepare_stock()
        draft = self.started_order()  # en preparación: aún sin lote
        self.assertEqual(self.recost(draft).status_code, 409)
        order = self.ready()
        self.adopt()
        other = make_company('Producción B')
        authenticate(self.client, make_admin(other, username='other-admin'))
        self.enable(other)
        self.assertEqual(self.recost(order).status_code, 404)

    def test_recost_weights_the_average_with_the_stock_before_the_lot(self):  # REV-02
        order = self.ready()
        inventory_services.record_movement(  # 100 cuñapés sueltos de antes, a 2.00 en la valoración inicial
            self.company.id, product_id=self.result.id, warehouse_id=self.warehouse.id, kind='in',
            quantity=Decimal('100'), user_id=self.user.id, user_name='prod-admin', reference='Seed sueltos')
        self.assertEqual(self.pack(order).status_code, 201)  # 36 cuñapés del lote salen antes del recálculo
        self.adopt(result=('100', '200.00'))
        body = self.recost(order).json()
        lot_unit = (Decimal(body['cost_total']) / Decimal('118')).quantize(Decimal('0.000001'))
        expected = ((Decimal('100') * Decimal('2.00') + Decimal('118') * lot_unit) / Decimal('218')).quantize(
            Decimal('0.000001'))
        self.assertEqual(costing_services.get_average_costs(self.company.id, [self.result.id])[self.result.id],
                         expected)

    def test_recost_reports_a_packing_that_cannot_be_costed(self):  # REV-04
        order = self.ready()
        self.assertEqual(self.pack(order).status_code, 201)
        self.adopt(skip=(self.bag,))  # sin promedio de la bolsa, el empaque no se puede valorizar
        response = self.recost(order)
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        self.assertIsNotNone(body['cost_total'])
        self.assertIsNone(body['packing']['packings'][0]['cost_total'])
        self.assertEqual((body['can_recost'], body['recost_blocker']), (False, 'missing_average'))  # EDGE-02

    def blocker(self, order):
        body = self.detail(order)
        return body['can_recost'], body['recost_blocker']

    def test_blocker_is_costing_disabled_when_the_module_is_off(self):  # AC-02
        order = self.ready()
        self.assertEqual(self.pack(order).status_code, 201)
        self.assertEqual(self.blocker(order), (False, 'costing_disabled'))

    def test_blocker_is_not_valued_when_there_is_no_initial_valuation(self):  # AC-03
        order = self.ready()
        CompanyModuleModel.objects.get_or_create(company_id=self.company.id, module_key='costing')
        self.assertEqual(self.blocker(order), (False, 'costing_not_valued'))

    def test_blocker_is_missing_average_for_an_ingredient(self):  # AC-04
        order = self.ready()
        self.adopt(skip=(self.cheese,))
        self.assertEqual(self.blocker(order), (False, 'missing_average'))

    def test_no_blocker_when_everything_is_available_or_nothing_to_recost(self):  # AC-05
        order = self.ready()
        self.assertEqual(self.pack(order).status_code, 201)
        self.adopt()
        self.assertEqual(self.blocker(order), (True, None))
        self.assertEqual(self.recost(order).status_code, 200)
        self.assertEqual(self.blocker(order), (False, None))  # todo costeado: nada que recalcular
        self.prepare_stock()
        in_preparation = self.started_order()  # sin lote todavía
        self.assertEqual(self.blocker(in_preparation), (False, None))

    def test_blocker_is_only_in_the_detail(self):  # API-01
        order = self.ready()
        listed = self.client.get(URL).json()['results']
        self.assertEqual([(o['can_recost'], o['recost_blocker']) for o in listed if o['id'] == order['id']],
                         [(False, None)])
