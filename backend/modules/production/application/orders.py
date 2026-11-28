"""Casos de uso de órdenes de producción; leen recetas, Catálogo e Inventario solo por puertos."""
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Protocol
from uuid import UUID

from modules.production.application.recipes import ProductCatalog
from modules.production.domain.packing import Packing, ProductRef
from modules.production.domain.production_order import (
    OrderCostUnavailable, OrderIngredient, OrderNotFound, OrderStateError, OrderStatus, OrderValidationError,
    ProductionOrder, parse_preparations)
from modules.production.domain.recipe import Recipe


@dataclass(frozen=True)
class WarehouseView:
    id: UUID
    name: str
    is_default: bool


class WarehouseDirectory(Protocol):
    def active(self) -> list[WarehouseView]: ...
    def names(self, warehouse_ids: Iterable[UUID]) -> dict[UUID, str]: ...


@dataclass(frozen=True)
class Actor:
    user_id: UUID | None
    user_name: str


@dataclass(frozen=True)
class LotView:
    id: UUID
    code: str


class StockGateway(Protocol):
    """Inventario: salidas de ingredientes y entrada del granel con lote. Lanza `InsufficientIngredients`,
    `RefrigerationRejected` u `OrderValidationError`."""

    def consume(self, order: ProductionOrder, lines: list[tuple[UUID, Decimal]], when: datetime,
                actor: Actor) -> None: ...

    def enter_lot(self, order: ProductionOrder, quantity: Decimal, when: datetime, actor: Actor) -> LotView: ...

    def release_lot(self, order: ProductionOrder, actor: Actor) -> None:
        """Libera el lote de la orden en Inventario (idempotente; no crea movimientos)."""

    def pack_out(self, order: ProductionOrder, packing: Packing, when: datetime, actor: Actor) -> None:
        """Salida de los cuñapés del lote y de las bolsas; lanza `InsufficientIngredients` con todos los faltantes."""

    def pack_in(self, packing: Packing, when: datetime, actor: Actor) -> None:
        """Entrada de los packs al stock disponible."""


class CostGateway(Protocol):
    """Costeo opcional: devuelve el costo total consumido (o `None` sin costo) y registra la entrada costeada."""

    def cost_consumption(self, order: ProductionOrder, lines: list[tuple[UUID, Decimal]],
                         when: datetime) -> Decimal | None: ...

    def cost_entry(self, order: ProductionOrder, quantity: Decimal, total_cost: Decimal, when: datetime,
                   already_out: Decimal = Decimal('0')) -> None: ...

    def is_active(self) -> bool: ...

    def availability(self) -> str:
        """`disabled` (módulo Costeo no habilitado), `not_valued` (sin valoración inicial) o `active`."""

    def has_average(self, product_ids: set[UUID]) -> bool: ...

    def ingredient_costs(self, order: ProductionOrder) -> dict[UUID, tuple[Decimal, Decimal]]: ...


class PackingCostGateway(Protocol):
    def cost_packing_outputs(self, order: ProductionOrder, packing: Packing, when: datetime) -> Decimal | None: ...

    def cost_packing_entry(self, packing: Packing, total_cost: Decimal, when: datetime) -> Decimal: ...


class PackingRepository(Protocol):
    def find(self, order_id: UUID, request_id: UUID) -> Packing | None: ...
    def list(self, order_id: UUID) -> list[Packing]: ...
    def add(self, packing: Packing) -> Packing: ...
    def save_cost(self, packing: Packing) -> None: ...


class ReleasePolicy(Protocol):
    """Mínimo de horas de refrigeración de la empresa (ajuste de Modularidad)."""

    def min_refrigeration_hours(self) -> int: ...


class RecipeSource(Protocol):
    def get(self, recipe_id: UUID, *, for_update: bool = False) -> Recipe | None: ...


class OrderRepository(Protocol):
    def get(self, order_id: UUID, *, for_update: bool = False) -> ProductionOrder | None: ...
    def save(self, order: ProductionOrder) -> ProductionOrder: ...
    def list(self, *, status: str = 'all', recipe_id: UUID | None = None, date_from: date | None = None,
             date_to: date | None = None): ...


BLOCKER_COSTING_DISABLED = 'costing_disabled'
BLOCKER_COSTING_NOT_VALUED = 'costing_not_valued'
BLOCKER_MISSING_AVERAGE = 'missing_average'


@dataclass(frozen=True)
class RecostAvailability:
    """`can`: hay costos vacíos que Costeo puede calcular ahora. `blocker`: por qué no, solo si hay costos vacíos."""
    can: bool
    blocker: str | None = None


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class ProductionOrders:
    def __init__(self, repository: OrderRepository, recipes: RecipeSource, catalog: ProductCatalog,
                 warehouses: WarehouseDirectory, clock: Callable[[], datetime] = _utc_now,
                 stock: StockGateway | None = None, costs: CostGateway | None = None,
                 policy: ReleasePolicy | None = None, packings: PackingRepository | None = None):
        self.packings = packings
        self.policy = policy
        self.stock = stock
        self.costs = costs
        self.repository = repository
        self.recipes = recipes
        self.catalog = catalog
        self.warehouses = warehouses
        self.clock = clock

    def get(self, order_id: UUID, *, for_update: bool = False) -> ProductionOrder:
        order = self.repository.get(order_id, for_update=for_update)
        if order is None:
            raise OrderNotFound
        return order

    def _warehouse_error(self, warehouse_id: UUID) -> list[str] | None:
        if warehouse_id not in {w.id for w in self.warehouses.active()}:
            return ['El almacén no existe o está inactivo.']
        return None

    def create(self, *, recipe_id: UUID, warehouse_id: UUID, preparations: object) -> ProductionOrder:
        errors: dict = {}
        try:
            parse_preparations(preparations)
        except ValueError as exc:
            errors['preparations'] = [str(exc)]
        recipe = self.recipes.get(recipe_id)
        if recipe is None:
            errors['recipe_id'] = ['La receta no existe.']
        elif not recipe.active:
            errors['recipe_id'] = ['La receta está inactiva.']
        message = self._warehouse_error(warehouse_id)
        if message:
            errors['warehouse_id'] = message
        if errors:
            raise OrderValidationError(errors)
        ids = {recipe.result_product_id, *(line.product_id for line in recipe.ingredients)}
        products = self.catalog.products(ids)
        result = products.get(recipe.result_product_id)
        if result is None or any(line.product_id not in products for line in recipe.ingredients):
            raise OrderValidationError({'recipe_id': ['La receta usa productos que ya no existen.']})
        order = ProductionOrder.create(
            recipe_id=recipe.id, recipe_name=recipe.name, result_product_id=result.id,
            result_product_name=result.name, result_unit_id=result.unit_id,
            result_unit_abbreviation=result.unit_abbreviation, yield_per_preparation=recipe.yield_quantity,
            warehouse_id=warehouse_id, preparations=preparations,
            ingredients=[OrderIngredient(line.product_id, products[line.product_id].name, line.unit_id,
                                         products[line.product_id].unit_abbreviation, line.quantity)
                         for line in recipe.ingredients])
        return self.repository.save(order)

    def update(self, order_id: UUID, *, warehouse_id: UUID, preparations: object) -> ProductionOrder:
        order = self.get(order_id, for_update=True)
        errors: dict = {}
        message = self._warehouse_error(warehouse_id)
        if message:
            errors['warehouse_id'] = message
        try:
            order.change_plan(warehouse_id=warehouse_id, preparations=preparations)
        except OrderValidationError as exc:
            errors.update(exc.errors)
        if errors:
            raise OrderValidationError(errors)
        return self.repository.save(order)

    def start(self, order_id: UUID) -> ProductionOrder:
        order = self.get(order_id, for_update=True)
        message = self._warehouse_error(order.warehouse_id)
        if message and order.status == 'draft':
            raise OrderValidationError({'warehouse_id': message})
        order.start(self.clock())
        return self.repository.save(order)

    def refrigerate(self, order_id: UUID, *, entered_at: object, actual_output: object, ingredients: object,
                    actor: Actor) -> ProductionOrder:
        """Pasa la orden a refrigeración: consume, ingresa el lote con su costo y cambia el estado (todo o nada).

        Debe correr dentro de una transacción: con la orden bloqueada, un reintento ve el estado ya cambiado.
        """
        order = self.get(order_id, for_update=True)
        if order.status != OrderStatus.IN_PREPARATION:
            raise OrderStateError('La orden no está en preparación.')
        now = self.clock()
        entered, output, consumption = order.validate_refrigeration(
            entered_at=entered_at, actual_output=actual_output, ingredients=ingredients, now=now)
        lines = [(line.product_id, consumption[line.product_id]) for line in order.ingredients
                 if consumption[line.product_id] > 0]
        if lines:
            self.stock.consume(order, lines, entered, actor)
        total = self.costs.cost_consumption(order, lines, entered) if lines and self.costs else None
        lot = self.stock.enter_lot(order, output, entered, actor)
        if total is not None:
            self.costs.cost_entry(order, output, total, entered)
        order.refrigerate(now=now, entered_at=entered, actual_output=output, consumption=consumption,
                          lot_id=lot.id, lot_code=lot.code, cost_total=total)
        return self.repository.save(order)

    def min_refrigeration_hours(self) -> int:
        return self.policy.min_refrigeration_hours()

    def release(self, order_id: UUID, *, actor: Actor) -> ProductionOrder:
        """Libera el lote tras el mínimo: orden `ready_to_pack` y lote disponible (todo o nada, idempotente).

        Debe correr dentro de una transacción: con la orden bloqueada, un reintento ve el estado ya cambiado.
        """
        order = self.get(order_id, for_update=True)
        if order.status == OrderStatus.READY_TO_PACK:
            return order
        changed = order.release(now=self.clock(), min_hours=self.min_refrigeration_hours(),
                                user_id=actor.user_id, user_name=actor.user_name)
        if not changed:
            return order
        self.stock.release_lot(order, actor)
        return self.repository.save(order)

    def recost_availability(self, order: ProductionOrder, packings: list[Packing]) -> RecostAvailability:
        """¿Se puede recalcular el costo y, si no, por qué? (única fuente de la regla; la usa el detalle).

        Sin lote o sin costos vacíos no hay nada que recalcular: `can=False` y sin motivo. Con costos vacíos el
        motivo, por prioridad, es: Costeo no habilitado, sin valoración inicial o falta el costo promedio de algún
        producto necesario (insumos para el lote; producto granel, bolsa y etiqueta para los empaques pendientes).
        """
        pending = [p for p in packings if p.cost_total is None]
        if not order.has_lot or (order.cost_total is not None and not pending):
            return RecostAvailability(False)
        state = self.costs.availability() if self.costs is not None else 'disabled'
        if state == 'disabled':
            return RecostAvailability(False, BLOCKER_COSTING_DISABLED)
        if state == 'not_valued':
            return RecostAvailability(False, BLOCKER_COSTING_NOT_VALUED)
        if order.cost_total is None:
            needed = {line.product_id for line in order.ingredients if line.actual_quantity}
        else:
            needed = {order.result_product_id}
            needed |= {pid for p in pending for pid in (p.bag_product_id, p.label_product_id) if pid}
        if needed and self.costs.has_average(needed):
            return RecostAvailability(True)
        return RecostAvailability(False, BLOCKER_MISSING_AVERAGE)

    def can_recost(self, order: ProductionOrder, packings: list[Packing]) -> bool:
        return self.recost_availability(order, packings).can

    def recost(self, order_id: UUID) -> ProductionOrder:
        """Recalcula el costo del lote y de los empaques que quedaron sin costo, al costo promedio vigente.

        Primero el lote (su entrada actualiza el promedio del granel, descontando lo ya empacado para pesar bien el
        saldo previo) y después cada empaque. Lo ya costeado no se toca (idempotente). Lanza `OrderCostUnavailable` si
        el lote no puede valorizarse y entonces no escribe nada. Un empaque que no puede valorizarse queda sin costo
        (se ve en la respuesta). Debe correr dentro de una transacción, con la orden bloqueada.
        """
        order = self.get(order_id, for_update=True)
        if not order.has_lot:
            raise OrderStateError('La orden aún no tiene lote para costear.')
        now = self.clock()
        packings = self.packings.list(order.id)
        if order.cost_total is None:
            lines = [(line.product_id, line.actual_quantity) for line in order.ingredients
                     if line.actual_quantity and line.actual_quantity > 0]
            total = self.costs.cost_consumption(order, lines, now) if lines and self.costs else None
            if total is None:
                raise OrderCostUnavailable(
                    'No hay costo para valorizar la orden: revisa que Costeo esté habilitado, que tenga la valoración '
                    'inicial adoptada y que cada insumo tenga costo promedio.')
            self.costs.cost_entry(order, order.actual_output, total, now,
                                  already_out=sum((p.bulk_quantity for p in packings), Decimal('0')))
            order.record_cost(total)
            order = self.repository.save(order)
        for packing in packings:
            if packing.cost_total is not None:
                continue
            total = self.costs.cost_packing_outputs(order, packing, now) if self.costs else None
            if total is not None:
                packing.record_cost(total, self.costs.cost_packing_entry(packing, total, now))
                self.packings.save_cost(packing)
        return order

    def pack(self, order_id: UUID, *, request_id: UUID, packs: object, pack_product_id: UUID,
             bag_product_id: UUID, actor: Actor, label_product_id: UUID | None = None,
             bag_per_pack: object = None) -> tuple[Packing, bool]:
        """Registra una tanda de packs de 6 (salidas, entrada, costo y registro; todo o nada).

        Devuelve `(empaque, creado)`.

        Debe correr dentro de una transacción: con la orden bloqueada, un reintento con el mismo `request_id`
        devuelve el empaque ya registrado sin nuevos movimientos.
        """
        order = self.get(order_id, for_update=True)
        existing = self.packings.find(order.id, request_id)
        if existing is not None:
            return existing, False
        if order.status != OrderStatus.READY_TO_PACK:
            raise OrderStateError('La orden no está lista para empacar.')
        wanted = {pack_product_id, bag_product_id} | ({label_product_id} if label_product_id else set())
        found = self.catalog.products(wanted)

        def ref(product_id: UUID) -> ProductRef | None:
            info = found.get(product_id)
            return ProductRef(info.id, info.name) if info is not None and info.active else None

        packing = Packing.create(order, request_id=request_id, packs=packs, pack=ref(pack_product_id),
                                 bag=ref(bag_product_id), user_id=actor.user_id, user_name=actor.user_name,
                                 label=ref(label_product_id) if label_product_id else None,
                                 label_requested=label_product_id is not None, bag_per_pack=bag_per_pack)
        now = self.clock()
        self.stock.pack_out(order, packing, now, actor)
        total = self.costs.cost_packing_outputs(order, packing, now) if self.costs else None
        self.stock.pack_in(packing, now, actor)
        unit_cost = self.costs.cost_packing_entry(packing, total, now) if total is not None else None
        packing.record_cost(total, unit_cost)
        return self.packings.add(packing), True
