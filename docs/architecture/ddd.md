# DDD del proyecto — Gestión de emprendimientos

> **Servicios (PB-SRV-001):** `modules/service_catalog` es el contexto de ofertas con precio BOB y duración, separado de Product y del inventario. Clave opcional `services` (requiere Catálogo), sin habilitación automática. Empresa obligatoria en repositorios y fachadas; `/api/services/` aplica admin/empresa activa/gate. Código recortado y siempre en mayúsculas, único si no está vacío por empresa. Fachada `get_service(company_id, id)` devuelve DTO inmutable, incluidos inactivos para consulta; `get_service_for_new_use` excluye inactivos. Ambos respetan habilitación. Consumidores futuros deben persistir snapshots propios de precio/duración. Personal es proveedor opcional de especialidades: mientras no esté integrado se permite null y se rechazan UUID no verificables. No hay stock, unidad, borrar, citas ni proformas en este contexto. Ver `ADR-administrar-catalogo-servicios-contexto`.

## 1. Objetivo

Este documento define una arquitectura basada en **Domain-Driven Design (DDD) pragmático** para una aplicación orientada inicialmente a pequeños emprendimientos que venden productos por canales como WhatsApp, Facebook e Instagram.

El objetivo del sistema es permitir controlar:

- ventas;
- pedidos;
- cobros;
- clientes;
- productos;
- gastos;
- reportes;
- rentabilidad básica.

La implementación propuesta usa:

- **Backend:** Django + Django REST Framework
- **Frontend:** Angular
- **Arquitectura:** Monolito modular
- **Enfoque:** DDD ligero por módulo funcional

La intención no es aplicar DDD de forma académica ni introducir complejidad innecesaria. Cada módulo debe representar una capacidad real del negocio.

---

# 2. Principios arquitectónicos

## 2.1 Monolito modular

El backend será inicialmente una sola aplicación Django y una sola base de datos, pero organizada en módulos de negocio.

```text
backend/
└── modules/
    ├── sales/
    ├── catalog/
    ├── customers/
    ├── expenses/
    └── reporting/
```

Cada módulo tendrá límites claros y no deberá acceder directamente a los detalles internos de otro módulo.

---

## 2.2 Estructura interna de un módulo

```text
module/
├── domain/
│   ├── entities/
│   ├── value_objects/
│   ├── services/
│   ├── repositories/
│   ├── events/
│   └── exceptions/
│
├── application/
│   ├── commands/
│   ├── queries/
│   ├── dto/
│   └── services/
│
├── infrastructure/
│   ├── django/
│   │   ├── models.py
│   │   ├── repositories.py
│   │   └── mappers.py
│   └── integrations/
│
└── api/
    ├── serializers.py
    ├── views.py
    └── urls.py
```

No todos los módulos necesitan todas estas carpetas desde el primer día. Deben crearse cuando exista una necesidad real.

---

# 3. Bounded Contexts iniciales

Los módulos principales del MVP serán:

1. **Sales**
2. **Catalog**
3. **Customers**
4. **Expenses**
5. **Reporting**

En una siguiente fase podrían añadirse:

- Inventory
- Production
- Suppliers
- Marketing
- Integrations
- Accounting

---

# 4. Módulo: Catalog

## 4.1 Responsabilidad

Gestionar los productos que el negocio ofrece.

El catálogo define qué se vende y a qué precio.

No debe encargarse de pedidos ni de pagos.

---

## 4.2 Entidades

### Product

Representa un producto comercializable.

Atributos sugeridos:

```text
id
name
description
sku
sale_price
active
created_at
updated_at
```

Ejemplo:

```text
Pack 10 cuñapés tradicionales
Precio: Bs 35
```

---

## 4.3 Value Objects

### Money

```text
amount
currency
```

Ejemplo:

```text
Money(35, "BOB")
```

Reglas:

- no permitir montos inválidos;
- usar Decimal;
- nunca usar float para dinero.

---

### ProductId

Identificador de producto.

Puede ser UUID para evitar acoplar el dominio a IDs autoincrementales.

---

## 4.4 Reglas de dominio

- El nombre de un producto es obligatorio.
- El precio de venta no puede ser negativo.
- Un producto desactivado no puede agregarse a nuevos pedidos.
- Un producto puede mantenerse históricamente aunque ya no se venda.

---

## 4.5 Casos de uso

### Commands

```text
CreateProduct
UpdateProduct
ActivateProduct
DeactivateProduct
ChangeProductPrice
```

### Queries

```text
GetProduct
ListProducts
SearchProducts
ListActiveProducts
```

---

## 4.6 Repository

```python
class ProductRepository:
    def get(self, product_id):
        ...

    def save(self, product):
        ...

    def list_active(self):
        ...
```

La interfaz pertenece al dominio.

La implementación Django pertenece a infrastructure.

---

# 5. Módulo: Customers

## 5.1 Responsabilidad

Gestionar la información de clientes.

Debe permitir conocer quién compra y facilitar futuras estrategias de retención.

---

## 5.2 Entidad principal

### Customer

```text
id
name
phone
email
notes
created_at
updated_at
```

Campos opcionales futuros:

```text
birthdate
preferred_channel
address
tags
```

---

## 5.3 Value Objects

### PhoneNumber

Permite normalizar números.

Ejemplo:

```text
+591 7xxxxxxx
```

---

### EmailAddress

Valida una dirección de correo.

---

## 5.4 Reglas de dominio

- Un cliente puede existir sin email.
- Para clientes que compran por WhatsApp, el teléfono puede funcionar como identificador práctico.
- No eliminar clientes con historial de ventas.
- Preferir desactivación o anonimización.

---

## 5.5 Casos de uso

### Commands

```text
CreateCustomer
UpdateCustomer
DeactivateCustomer
```

### Queries

```text
GetCustomer
SearchCustomers
ListCustomers
GetCustomerPurchaseHistory
```

---

# 6. Módulo: Sales

## 6.1 Responsabilidad

Gestionar el ciclo completo de:

```text
Pedido → venta → entrega → cobro
```

Es uno de los contextos centrales del sistema.

---

## 6.2 Aggregate Root: Order

Order será el agregado principal.

```text
Order
├── OrderItem
└── Payment references
```

El agregado debe garantizar la consistencia del pedido.

---

## 6.3 Entidad: Order

Campos conceptuales:

```text
id
customer_id
status
payment_status
sales_channel
order_date
delivery_date
subtotal
discount
total
notes
created_at
updated_at
```

---

## 6.4 Entidad: OrderItem

```text
id
product_id
product_name
unit_price
quantity
subtotal
```

Se recomienda guardar un snapshot del nombre y precio del producto.

Esto evita que modificar posteriormente el catálogo cambie históricamente una venta.

---

## 6.5 Entidad: Payment

```text
id
order_id
amount
payment_method
payment_date
reference
status
```

---

## 6.6 Value Objects

### OrderStatus

```text
NEW
IN_PREPARATION
READY
DELIVERED
CANCELLED
```

---

### PaymentStatus

```text
PENDING
PARTIAL
PAID
REFUNDED
```

---

### SalesChannel

```text
WHATSAPP
FACEBOOK
INSTAGRAM
STORE
FAIR
OTHER
```

---

### PaymentMethod

```text
CASH
QR
BANK_TRANSFER
CARD
OTHER
```

---

### Money

Compartido con Catalog.

---

## 6.7 Reglas de dominio

Ejemplos:

- Un pedido debe contener al menos un producto.
- La cantidad de un producto debe ser mayor a cero.
- Un pedido cancelado no puede entregarse.
- Un pedido entregado no debería volver a estado NEW.
- El total se calcula dentro del dominio.
- El total no debe ser introducido manualmente.
- Un pago no puede tener monto negativo.
- La suma de pagos determina el PaymentStatus.
- Entregado y pagado son conceptos independientes.
- Un pedido puede estar entregado y pendiente de pago.
- Un producto desactivado no puede agregarse a nuevos pedidos.
- Cancelar una orden puede requerir una razón.

---

## 6.8 Comportamientos del Aggregate

Ejemplo conceptual:

```python
class Order:

    def add_item(self, product_id, name, unit_price, quantity):
        ...

    def change_quantity(self, item_id, quantity):
        ...

    def apply_discount(self, discount):
        ...

    def mark_in_preparation(self):
        ...

    def mark_ready(self):
        ...

    def deliver(self):
        ...

    def cancel(self, reason):
        ...

    def calculate_total(self):
        ...
```

Se debe evitar que el estado se cambie directamente:

```python
order.status = "DELIVERED"
```

Preferir:

```python
order.deliver()
```

---

## 6.9 Casos de uso

### Commands

```text
CreateOrder
AddOrderItem
RemoveOrderItem
ChangeOrderItemQuantity
ApplyOrderDiscount
ConfirmOrder
StartOrderPreparation
MarkOrderReady
DeliverOrder
CancelOrder
RegisterPayment
RefundPayment
```

### Queries

```text
GetOrder
ListOrders
SearchOrders
ListPendingOrders
ListPendingDeliveries
ListPendingPayments
ListOrdersByCustomer
ListOrdersByDateRange
```

---

## 6.10 Eventos de dominio

No son obligatorios en el MVP, pero algunos eventos útiles serían:

```text
OrderCreated
OrderDelivered
OrderCancelled
PaymentRegistered
OrderFullyPaid
```

En una fase posterior pueden utilizarse para:

- notificaciones;
- actualización de reporting;
- integraciones;
- inventario;
- WhatsApp.

---

# 7. Módulo: Expenses

## 7.1 Responsabilidad

Registrar y clasificar los gastos del negocio.

---

## 7.2 Aggregate Root: Expense

Campos:

```text
id
description
amount
category_id
expense_date
payment_method
supplier_name
notes
status (ACTIVE | VOIDED)
voided_at
created_at
updated_at
```

`receipt_url` y `ExpenseType` quedan fuera del MVP (ningún REQ-EXP los pide); añadirlos después es una migración aditiva.

---

## 7.3 Entidad: ExpenseCategory

Ejemplos:

```text
Materia prima
Empaque
Marketing
Delivery
Transporte
Servicios
Equipamiento
Otros
```

---

## 7.4 Value Objects

### ExpenseType

Opcionalmente puede clasificarse el gasto:

```text
VARIABLE
FIXED
```

Esto puede ayudar posteriormente en reportes.

---

## 7.5 Reglas de dominio

- El monto debe ser mayor a cero.
- Todo gasto debe tener una fecha.
- Todo gasto debe pertenecer a una categoría.
- Categorías utilizadas históricamente no deberían eliminarse físicamente.
- Un gasto vigente puede editarse; un gasto **anulado** no (la anulación es lógica e irreversible, sin motivo; no existe borrado físico de gastos ni de categorías).
- El cierre contable no existe en el MVP.
- `payment_method` es opcional en la entrada y vale `CASH` por omisión; Expenses tiene su propio enum (no importa el de Sales).
- El nombre de categoría es único sin distinguir mayúsculas.

---

## 7.6 Casos de uso

### Commands

```text
CreateExpense
UpdateExpense
VoidExpense
CreateExpenseCategory
RenameExpenseCategory
ActivateExpenseCategory
DeactivateExpenseCategory
```

### Queries

```text
GetExpense
ListExpenses            (rango de fechas, categoría y estado son filtros)
GetExpenseCategory
ListExpenseCategories
```

---

# 8. Módulo: Reporting

## 8.1 Responsabilidad

Transformar información de otros módulos en indicadores útiles para decisiones.

Reporting no debería ser dueño de las ventas ni de los gastos.

Solo consulta y agrega información.

---

## 8.2 Indicadores iniciales

### Ventas

```text
Total de ventas
Cantidad de pedidos
Ticket promedio
Ventas por día
Ventas por mes
Ventas por canal
Ventas por producto
Ventas por cliente
```

### Gastos

```text
Total de gastos
Gastos por categoría
Gastos por periodo
```

### Rentabilidad

Inicialmente:

```text
Ganancia estimada = Ventas del periodo - Gastos vigentes del periodo
```

Ventas del periodo = suma del `total` de los pedidos **válidos** (no cancelados y con al menos un ítem) con `order_date` en el rango, base devengada; los cobros no intervienen y los pagos de pedidos cancelados se ignoran en el MVP. Los gastos anulados no suman. Las listas de pendientes de entrega y de cobro reflejan el estado actual de todos los pedidos y no dependen del periodo. La semana va de lunes a domingo.

Debe llamarse explícitamente "resultado simple" o "ganancia estimada" mientras no exista un módulo de costos de producción completo.

---

## 8.3 Casos de uso

### Queries

```text
GetDashboardSummary
GetSalesReport
GetExpenseReport
GetProfitabilityReport
GetSalesByProduct
GetSalesByChannel
GetTopCustomers
GetMonthlyTrend
```

---

## 8.4 Regla arquitectónica

Reporting puede leer información de otros módulos.

No debe modificarla.

Ejemplo:

```text
Reporting → Sales
Reporting → Expenses
Reporting → Customers
Reporting → Catalog
```

Nunca:

```text
Reporting → modificar Order
```

---

# 9. Dependencias entre módulos

Dependencias recomendadas:

```text
Customers
    ↑
Sales ───→ Catalog
  │
  └────→ Payments

Expenses

Reporting ──→ Sales
          ├─→ Expenses
          ├─→ Customers
          └─→ Catalog
```

Sales puede referenciar:

```text
customer_id
product_id
```

pero no debería manipular directamente los modelos internos de Customers o Catalog.

---

# 10. Comunicación entre módulos

Inicialmente pueden utilizarse Application Services.

Ejemplo:

```python
catalog_service.get_product(product_id)
```

o interfaces:

```python
class ProductQueryService:
    def get_product_for_sale(self, product_id):
        ...
```

Evitar:

```python
from modules.catalog.infrastructure.django.models import ProductModel
```

desde el módulo Sales.

**Convención:** la única vía de entrada de un módulo a otro es su fachada `modules/<modulo>/services.py`, que cablea sus propios repositorios y devuelve DTO inmutables (dataclasses congeladas), nunca entidades ni modelos. Hoy existen `modules/catalog/services.py` (`get_product_for_sale`) y `modules/customers/services.py` (`get_customer_for_sale`, `get_customer_names`), consumidas por Sales a través de puertos (`sales/application/ports.py`) y adaptadores (`sales/infrastructure/adapters.py`). Además existen `modules/sales/services.py` y `modules/expenses/services.py`, fachadas **de solo lectura** (totales, agrupaciones y pendientes) que consume Reporting a través de sus puertos (`reporting/application/ports.py`) y adaptadores (`reporting/infrastructure/adapters.py`).

Dependencias permitidas, siempre y solo mediante `services.py`: `sales → {catalog, customers}` (más `sales → accounting` y `sales → inventory` para sus integraciones opcionales), `reporting → {sales, expenses, customers, accounting}` (`accounting` solo para leer el libro: `get_ledger_report`, CONT-05); `catalog`, `customers` y `expenses` no importan a ningún módulo de negocio y nadie importa `reporting`. Además, `sales → modularity` (solo `modularity.services`, desde `sales/infrastructure/adapters.py`) para leer su configuración. **Importación de datos (`data_import`, TASK-cargar-ventas-desde-archivo):** contexto de orquestación (no es un módulo habilitable) que carga ventas desde CSV/Excel. Depende solo, y por `services.py`, de `{sales, catalog, customers, purchases, inventory, costing, accounting}`; para ello `catalog`, `customers`, `purchases` y `sales` exponen fachadas de escritura `*_for_import` / `import_*` que ejecutan sus propios casos de uso y traducen sus errores a `shared.import_errors.ImportRejected`. Nadie importa `data_import`. Ver `docs/adr/ADR-cargar-ventas-desde-archivo-*.md`. Un test (`modules/sales/tests/test_boundaries.py`) comprueba este mapa y que los módulos consumidores solo lo hagan desde sus adaptadores. Reporting no tiene modelos ni migraciones.

---

# 11. Shared Kernel

Debe ser muy pequeño.

Ejemplo:

```text
shared/
└── domain/
    ├── money.py
    ├── ids.py
    ├── date_range.py
    └── exceptions.py
```

No convertir shared en un lugar para lógica genérica de negocio.

---

> **Nota:** `backend/modules/accounts/` contiene la identidad: el modelo de usuario propio (`AUTH_USER_MODEL`), la empresa (`Company`), el rol (`User.role`, hoy solo `admin`), el login y el registro público (`POST /api/auth/register/`, que crea la empresa y su primer admin) y el permiso por defecto de la API (`CompanyAdminPermission`). Es infraestructura de identidad, no un bounded context de negocio: sin `domain/` ni `application/`, y los módulos de negocio **no la importan** (lo comprueba `test_boundaries.py`); reciben la empresa como un `company_id` derivado del usuario autenticado (`shared/tenancy.py`).

> **Nota (módulos por empresa, PB-MOD-001):** `backend/modules/modularity/` es configuración de la empresa, no un bounded context de negocio (ni los módulos de negocio ni `accounts` lo importan; `test_boundaries.py` lo trata como no-negocio). Define el catálogo de módulos en código (`domain/modules.py`: `access` y `catalog` base; `customers`, `sales`, `expenses`, `reporting`, `purchases`, `inventory`) con dependencias obligatorias y opcionales, guarda por empresa los módulos habilitados (`modularity_company_module`, `company_id` sin FK; los valores por defecto se siembran en la primera lectura, sin migración por empresa) y expone `GET /api/modules/` y `POST /api/modules/<key>/enable|disable/`. Mapa: sales→catalog; reporting sin dependencias obligatorias (Ventas, Gastos y Clientes son fuentes opcionales; PB-REP-001); purchases→catalog, expenses; inventory→catalog. Ocultar un módulo solo afecta al menú y a las rutas del frontend: el bloqueo 403 en la API de negocio llega con PB-MOD-002 (en PB-MOD-001 se la llamó PB-MOD-004; PB-MOD-004 queda para la desactivación segura de datos). Ver `docs/adr/ADR-habilitar-modulos-por-empresa-modelo-y-contrato.md`.

> **Nota (configuración por módulo y empresa, PB-CFG-001):** `modularity` también guarda los **ajustes** de cada módulo por empresa. El catálogo de ajustes vive en código (`domain/settings.py`, tipos `choice`, `percent`, `boolean` e `integer`; sin secretos) con su valor inicial; sin fila guardada (`modularity_company_setting`) rige el inicial. Cada cambio real (y cada habilitar/deshabilitar módulo) queda en `modularity_setting_change`, append-only, con usuario, fecha y valores anterior/nuevo. API: `GET/PATCH /api/settings/<modulo>/` y `GET /api/settings/<modulo|modules>/history/`. Ventas lee su configuración por `modules/modularity/services.py::get_sales_settings` (descuento máximo validado en `Order.apply_discount`; canal y método predeterminados son sugerencias de la UI). Ver `docs/adr/ADR-configuracion-por-modulo-y-empresa-modelo-y-contrato.md`.

**Multiempresa simple (aislamiento por empresa).** Cada usuario pertenece a una sola empresa y solo ve y modifica los datos de ella. Reglas: (1) cada tabla raíz de negocio (`catalog_product`, `customers_customer`, `sales_order`, `expenses_category`, `expenses_expense`) tiene `company_id` (UUID obligatorio e indexado, sin FK entre módulos); `sales_order_item` y `sales_payment` heredan la empresa de su pedido; (2) la empresa sale **siempre** del token, nunca de la ruta, query ni cuerpo; (3) los repositorios `Django…Repository(company_id)` exigen la empresa en el constructor y filtran toda consulta; las fachadas `services.py` reciben `company_id` como primer argumento y los adaptadores de Sales y Reporting se construyen con él (puertos y casos de uso no cambian); (4) un id de otra empresa responde 404; (5) las entidades de dominio no conocen la empresa; (6) las unicidades (categoría de gasto, teléfono) son por empresa. Un repositorio o consulta nuevos **deben** filtrar por empresa: `accounts/test_guards.py` y las pruebas de fuga de cada módulo lo vigilan.

# 12. Estructura sugerida del backend Django

```text
backend/
├── manage.py
│
├── config/
│   ├── settings/
│   ├── urls.py
│   └── wsgi.py
│
├── modules/
│
│   ├── catalog/
│   │   ├── domain/
│   │   ├── application/
│   │   ├── infrastructure/
│   │   └── api/
│   │
│   ├── customers/
│   │   ├── domain/
│   │   ├── application/
│   │   ├── infrastructure/
│   │   └── api/
│   │
│   ├── sales/
│   │   ├── domain/
│   │   ├── application/
│   │   ├── infrastructure/
│   │   └── api/
│   │
│   ├── expenses/
│   │   ├── domain/
│   │   ├── application/
│   │   ├── infrastructure/
│   │   └── api/
│   │
│   └── reporting/
│       ├── application/
│       ├── infrastructure/
│       └── api/
│
└── shared/
    └── domain/
```

---

# 13. Django Models vs Domain Entities

El dominio no debería depender directamente de Django.

Ejemplo:

```python
@dataclass
class Order:
    id: UUID
    customer_id: UUID
    status: OrderStatus
    items: list[OrderItem]
```

Mientras que infrastructure puede contener:

```python
class OrderModel(models.Model):
    id = models.UUIDField(...)
    customer_id = models.UUIDField(...)
    status = models.CharField(...)
```

Se puede utilizar un mapper:

```text
OrderModel ↔ Order
```

Sin embargo, para mantener el MVP pragmático, no es obligatorio separar absolutamente todos los modelos Django desde el primer día.

Conviene hacerlo especialmente en dominios con lógica relevante como Sales.

---

# 14. API REST

Ejemplos de endpoints:

## Catalog

```text
GET    /api/products
POST   /api/products
GET    /api/products/{id}
PATCH  /api/products/{id}
POST   /api/products/{id}/activate
POST   /api/products/{id}/deactivate
```

## Customers

```text
GET    /api/customers
POST   /api/customers
GET    /api/customers/{id}
PATCH  /api/customers/{id}
POST   /api/customers/{id}/activate
POST   /api/customers/{id}/deactivate
```

## Sales

```text
GET    /api/orders/                         filtros: status, payment_status, sales_channel, customer_id,
                                            date_field + date_from + date_to, has_balance, ordering
POST   /api/orders/
GET    /api/orders/{id}/
PATCH  /api/orders/{id}/

POST   /api/orders/{id}/items/
PATCH  /api/orders/{id}/items/{item_id}/
DELETE /api/orders/{id}/items/{item_id}/
POST   /api/orders/{id}/discount/

POST   /api/orders/{id}/prepare/
POST   /api/orders/{id}/ready/
POST   /api/orders/{id}/deliver/
POST   /api/orders/{id}/cancel/

POST   /api/orders/{id}/payments/
```

Contrato completo en `docs/adr/ADR-ciclo-pedido-entrega-cobro-contrato-api.md`.

## Expenses

```text
GET    /api/expenses
POST   /api/expenses
GET    /api/expenses/{id}
PATCH  /api/expenses/{id}
POST   /api/expenses/{id}/void       (anulación lógica; no hay DELETE)

GET    /api/expense-categories
POST   /api/expense-categories
GET    /api/expense-categories/{id}
PATCH  /api/expense-categories/{id}
POST   /api/expense-categories/{id}/activate
POST   /api/expense-categories/{id}/deactivate
```

Contrato completo en `docs/adr/ADR-gastos-reporting-mvp-contrato-api-gastos.md`.

## Reporting

```text
GET /api/reports/dashboard
GET /api/reports/sales
GET /api/reports/expenses
GET /api/reports/sales-by-channel
GET /api/reports/top-products
GET /api/reports/top-customers
GET /api/reports/pending
```

Solo lectura. Contrato completo en `docs/adr/ADR-gastos-reporting-mvp-contrato-api-reportes.md`.

---

# 15. Frontend Angular

Angular también debería organizarse por funcionalidad.

```text
src/app/

├── core/
│   ├── auth/
│   ├── interceptors/
│   └── layout/
│
├── shared/
│   ├── components/
│   ├── pipes/
│   └── directives/
│
└── features/
    ├── sales/
    ├── products/
    ├── customers/
    ├── expenses/
    └── reporting/
```

---

# 16. Angular: módulo Sales

```text
features/sales/
├── pages/
│   ├── order-list/
│   ├── order-detail/
│   └── order-create/
│
├── components/
│   ├── order-form/
│   ├── order-items/
│   ├── order-status/
│   └── payment-form/
│
├── services/
│   └── sales-api.service.ts
│
├── models/
│   ├── order.ts
│   └── payment.ts
│
└── sales.routes.ts
```

---

# 17. Angular: módulo Products

```text
features/products/
├── pages/
│   ├── product-list/
│   └── product-form/
├── components/
├── services/
│   └── products-api.service.ts
└── models/
```

---

# 18. Angular: módulo Customers

```text
features/customers/
├── pages/
│   ├── customer-list/
│   └── customer-detail/
├── components/
├── services/
└── models/
```

---

# 19. Angular: módulo Expenses

```text
features/expenses/
├── pages/
│   ├── expense-list/
│   └── expense-form/
├── components/
├── services/
└── models/
```

---

# 20. Angular: Reporting y Dashboard

```text
features/reporting/
├── pages/
│   ├── dashboard/          (ruta /dashboard/main)
│   └── reports/            (ruta /reports)
├── components/
│   ├── period-selector/
│   └── report-card/
├── models/
└── services/
```

---

# 21. Flujo ejemplo: Crear pedido

Frontend:

```text
OrderCreatePage
    ↓
SalesApiService
    ↓
POST /api/orders
```

Backend:

```text
API View
    ↓
CreateOrderCommand
    ↓
CreateOrderHandler
    ↓
Order Aggregate
    ↓
OrderRepository
    ↓
Django ORM
```

---

# 22. Flujo ejemplo: Registrar pago

```text
POST /api/orders/{id}/payments
```

Application:

```text
RegisterPayment
```

Dominio:

```text
Order / Payment
```

Reglas:

```text
payment.amount > 0
payment.amount <= saldo permitido
actualizar estado del pago
```

Resultado:

```text
PENDING
   ↓
PARTIAL
   ↓
PAID
```

---

# 23. MVP recomendado

## Fase 1

### Catalog

- crear producto;
- editar producto;
- listar productos;
- desactivar producto.

### Customers

- crear cliente;
- buscar cliente;
- editar cliente;
- historial básico.

### Sales

- crear pedido;
- agregar productos;
- cambiar estado;
- registrar pago;
- listar pedidos;
- filtrar pedidos.

### Expenses

- registrar gasto;
- categorías;
- filtros.

### Reporting

- ventas del periodo;
- gastos del periodo;
- ganancia estimada;
- pedidos pendientes;
- productos más vendidos.

---

# 24. Funcionalidades que NO deberían entrar inicialmente

Evitar en el MVP:

```text
Microservicios
Event Sourcing
CQRS completo
Kafka
Sagas
Contabilidad completa
Inventario avanzado
Producción avanzada
Facturación electrónica
WhatsApp automático
IA generativa
Multiempresa compleja
```

Estas capacidades pueden incorporarse cuando el producto haya validado su uso.

> **Nota:** "Multiempresa compleja" sigue fuera de alcance (jerarquías de empresas, usuarios en varias empresas, transferencias, roles por empresa). Lo que sí existe es la **multiempresa simple** descrita en la sección de módulos: una empresa por usuario, aislamiento por columna `company_id` y un único rol `admin`.

---

# 25. Evolución futura: Production

Cuando el sistema necesite controlar el costo real de fabricación de cuñapés, crear un nuevo bounded context:

```text
production/
```

Entidades posibles:

```text
Recipe
Ingredient
ProductionBatch
RecipeIngredient
```

Ejemplo:

```text
Recipe: Pack cuñapé tradicional

4 kg almidón
2 kg queso
20 huevos
2 litros leche
```

Production podrá calcular:

```text
Costo por lote
Costo unitario
Costo por producto
```

Reporting podrá consumir esa información para obtener margen real.


> **Nota (movimientos de inventario, PB-INV-004):** `inventory` guarda el libro append-only `StockMovement` (`inventory_stock_movement`): entrada o salida con cantidad positiva (`Decimal`), producto (sin FK, es de `catalog`), almacén, fecha, usuario (id y nombre), referencia/motivo y origen opcional (`source_type` de un catálogo cerrado en el dominio + `source_id` + `source_line`). Es idempotente por operación de origen (restricción única parcial) y se revierte con un contramovimiento vinculado; el saldo es Σ entradas − Σ salidas y se calcula, no se guarda. Otros módulos (Ventas, Compras, Ajustes) lo escriben solo por `modules/inventory/services.py` (`record_movement`, `reverse_movement`, `get_balance`); `inventory` lee datos de producto por `catalog.services.get_products_for_inventory` desde su adaptador (`inventory → catalog`). `InventoryConfig.ready()` registra el proveedor de `shared/stock_history` y el saldo del libro sustituye al adaptador nulo de `WarehouseActivity`. API de solo lectura: `GET /api/stock-movements/` y `/<id>/`. Ver `docs/adr/ADR-inventario-movimientos-trazables-registro-idempotente-y-saldo.md`.

> **Nota (inventario base, PB-INV-001/002):** `backend/modules/inventory/` ya existe como bounded context con el `Warehouse` (almacén por empresa, uno predeterminado sembrado en la primera lectura, nombres únicos) y sin dependencias de otros módulos de negocio. La `UnitOfMeasure` (unidad de medida) y los campos `tracks_stock` / `base_unit` del producto viven en `catalog` (la pantalla está bajo Inventario, y la API de unidades exige el módulo `inventory` habilitado). El bloqueo por historial de movimientos se consulta por el puerto neutro `shared/stock_history.py` (sin proveedor registrado no hay historial) y la desactivación de almacenes por el puerto `WarehouseActivity` (adaptador nulo hoy). Los movimientos, saldos y recepciones llegan con sus historias y deben registrar esos proveedores. Ver `docs/adr/ADR-inventario-stock-almacenes-unidades-propiedad-y-fronteras.md`.

> **Nota (consulta de existencias, PB-INV-005):** `GET /api/stock/` compone en `inventory` los productos con control de stock (por `catalog.services.list_products_for_inventory`) × los almacenes con los saldos agregados del libro; un par sin movimientos vale 0 y el estado del saldo (`zero/positive/negative`) se deriva, nunca se almacena. Sin tablas ni migraciones nuevas; la composición en memoria es adecuada al volumen del MVP (pasar a una consulta en BD si crece).

> **Nota (existencias iniciales, PB-INV-003):** la apertura se registra en el libro de movimientos de PB-INV-004 (sin tablas ni migraciones propias; el saldo sigue calculándose del libro). `StockOpening` (almacén, fecha, referencia, líneas; dominio sin Django) la valida y `RegisterOpening` la compone con `RecordMovement`: una entrada (`in`) por línea con cantidad > 0, origen `inventory_opening` + `opening_id` generado por el cliente, todo o nada bajo el bloqueo del almacén, idempotente (mismo id y mismo contenido → réplica 200; distinto → 409) y solo para pares producto+almacén sin movimientos previos (409 `stock_history_exists`). Una línea con cantidad 0 no genera movimiento (el libro exige cantidad > 0). API: `POST /api/stock/openings/`, `GET /api/stock/` (existencias agrupadas del libro) y `GET /api/stock/opening-check/`; los movimientos se leen con `/api/stock-movements/`. Ver `docs/adr/ADR-registrar-existencias-iniciales-apertura-sobre-libro-de-movimientos.md`.

> **Nota (ajustes de existencias, PB-INV-006):** `inventory` guarda el ajuste confirmado `StockAdjustment` (`inventory_stock_adjustment`, solo se inserta): producto, almacén, saldo del sistema al confirmar, cantidad contada (≥ 0, 3 decimales), diferencia (≠ 0, calculada por el dominio), motivo obligatorio, usuario y el movimiento que generó (`OneToOne`). `ConfirmAdjustment` toma el bloqueo del almacén, devuelve la réplica si la clave del cliente (`adjustment_id`) ya existe, compara el saldo vigente con el «saldo esperado» que vio la persona (si cambió: 409 `balance_changed` con el saldo vigente y no registra nada) y registra con `RecordMovement` una entrada o salida de origen `inventory_adjustment`. Diferencia cero no crea ajuste ni movimiento (409 `no_difference`). El estado «revertido» se deriva del movimiento vinculado (la reversión llega con PB-INV-008). API: `POST/GET /api/stock-adjustments/`, `GET /api/stock-adjustments/<id>/` y `GET /api/stock-adjustments/balance/`. Ver `docs/plans/PLAN-2026-10-28-ajustar-existencias-con-motivo.md`.

> **Nota (política de stock negativo, PB-INV-007):** el ajuste `inventory.allow_negative_stock` (tipo `boolean`, defecto `false`) vive en el catálogo de `modularity`; `inventory` lo lee por el puerto `InventoryPolicy` (adaptador `ModularityInventoryPolicy` sobre `modularity.services.get_inventory_settings`) dentro del bloqueo del almacén, así que validar y registrar es atómico. Nueva dependencia permitida `inventory → modularity` (solo fachada). `RecordMovement`/`ReverseMovement` ya no reciben `allow_negative`; el rechazo es `InsufficientStock` → 409 `insufficient_stock` con producto, almacén, `requested` y `available`.

> **Nota (cuentas y métodos de pago, PB-ACC-001):** `backend/modules/accounting/` es el contexto de Contabilidad (clave de módulo `accounting`, sin dependencias obligatorias, opcionales `sales` y `receivables`, no habilitado por defecto). Guarda **cuentas destino** por empresa (`accounting_account`: nombre único sin distinguir mayúsculas, moneda `BOB`/`USD`, activa/inactiva; no se borran) y el **mapeo método → cuenta** (`accounting_method_mapping`, una fila por `(company_id, method)`; sin fila = método activo sin destino). El catálogo de métodos (`CASH, QR, BANK_TRANSFER, CARD, OTHER`) vive en el dominio y coincide por código con Ventas y Cobros (un test lo comprueba). Solo una cuenta activa en `BOB` puede ser destino de un método activo; no se desactiva una cuenta con métodos activos asignados (409 `account_in_use`). API admin en `/api/accounting/` (`accounts/`, `payment-methods/`), sin exigir el módulo habilitado para poder configurar antes. Habilitar `accounting` exige mapeo completo: `modularity` consulta el puerto neutro `shared/enable_preconditions.py` (que `accounting` registra en `AppConfig.ready`) y responde 409 `incomplete_configuration`; así no hay dependencia `modularity → accounting`. Fachada `accounting/services.py::resolve_account(company_id, method)` para las historias de entradas (la cuenta se congelará en cada entrada). Ver `docs/adr/ADR-crear-cuentas-mapear-metodos-pago-modulo-y-contrato.md`.

> **Nota (salida de inventario al entregar, PB-INT-002):** Ventas orquesta y Inventario ejecuta. `DeliverOrder` (`sales/application/commands.py`) entrega el pedido y, con Inventario habilitado, registra una salida por cada producto que controla stock (cantidades sumadas por producto) en el almacén elegido, todo dentro de la transacción de la petición que ya bloquea la fila del pedido; el orden de bloqueos es pedido → almacén. Puerto `StockOutput` con el adaptador `StockOutputAdapter` (`sales/infrastructure/adapters.py`) sobre `inventory.services`; nueva dependencia permitida `sales → inventory` (solo fachada y solo desde el adaptador). Inventario aporta `RecordOutputs`/`record_outputs` (lote bajo un único bloqueo del almacén: valida todas las líneas, aplica la política de negativo, informa todas las líneas faltantes en `InsufficientStock.shortages` y registra todo o nada) y lecturas (`list_active_warehouses`, `get_balances`, `get_stock_products`, `allow_negative_stock`, `list_movements_for_source`). La identidad de origen es `(sales_order, <order.id>, <product_id>)`; `reference` = código del pedido. Sin migraciones: la salida del pedido se lee del libro. API: `GET /api/orders/<id>/delivery-preview/` (informativo), `POST /api/orders/<id>/deliver/` acepta `warehouse_id` (400 de campo; 409 `insufficient_stock` con `lines`, `no_active_warehouse`), `GET /api/orders/<id>/` incluye `stock_output` y `GET /api/stock-movements/` acepta `source_id`. Ver `docs/adr/ADR-ventas-inventario-salida-al-entregar-orquestacion-y-contrato.md`.

> **Nota (pagos de Ventas en el libro de entradas, PB-ACC-003):** cada pago de un pedido crea su entrada (`origin_kind=PRODUCT`, `origin_id` = id del pago) cuando `accounting` está habilitado. `RegisterPayment` (`sales/application/commands.py`) usa el puerto `PaymentLedger` con el adaptador `PaymentLedgerAdapter` (`sales/infrastructure/adapters.py`), que llama a `accounting.services.resolve_account` y `record_entry`; nueva dependencia permitida `sales → accounting` (solo fachada y solo desde el adaptador; `accounting` no importa `sales`). La entrada se registra antes de `save`, dentro de la transacción de la petición que ya bloquea el pedido: sin cuenta destino (409 `payment_method_without_account`) o con rechazo del libro (409 `ledger_rejected`/`ledger_conflict`) no queda pago, saldo ni entrada. Idempotencia del pago: `idempotency_key` opcional en `POST /api/orders/<id>/payments/` (único por pedido en `sales_payment`, huella `request_digest`; replay 200, otros datos 409 `idempotency_key_reused`). Con `accounting` deshabilitado el flujo no cambia. Ver `docs/adr/ADR-pagos-ventas-libro-entradas-integracion-e-idempotencia.md`.

---

# 26. Evolución futura: Inventory

Nuevo bounded context:

```text
inventory/
```

Conceptos:

```text
StockItem
StockMovement
Warehouse
InventoryAdjustment
```

Production podrá consumir materias primas del inventario.

Sales podrá descontar productos terminados.

---

# 27. Evolución futura: Integrations

Nuevo bounded context:

```text
integrations/
```

Responsabilidades:

```text
WhatsApp
Facebook
Instagram
QR / pagos
notificaciones
```

Un mensaje de WhatsApp podría generar un:

```text
OrderDraft
```

que el usuario confirme antes de convertirlo en Order.

---

# 28. Convenciones

## Commands

Nombrar usando verbos:

```text
CreateOrder
DeliverOrder
CancelOrder
RegisterPayment
CreateExpense
```

## Queries

```text
GetOrder
ListOrders
SearchCustomers
GetDashboardSummary
```

## Domain Events

Pasado:

```text
OrderCreated
OrderDelivered
PaymentRegistered
ExpenseCreated
```

---

# 29. Regla principal del proyecto

DDD debe ayudar a expresar el negocio.

Si una abstracción no representa una necesidad real del negocio, no debe introducirse todavía.

La prioridad del proyecto será:

```text
claridad del dominio
    >
separación modular
    >
testabilidad
    >
velocidad de evolución
    >
pureza arquitectónica
```

---

# 30. Arquitectura objetivo del MVP

```text
Angular
   │
   │ REST
   ▼
Django REST Framework
   │
   ├── Catalog
   ├── Customers
   ├── Sales
   ├── Expenses
   └── Reporting
           │
           ▼
       PostgreSQL
```

Todo desplegado inicialmente como un monolito modular.

---

# 31. Resumen

> **Nota (PB-ODO-001):** `dentistry` extiende la identidad de `customers` sin copiarla: perfil único por `(company_id, customer_id)`, ID de API igual al del cliente, antecedentes opcionales y auditoría transaccional. Nueva dependencia permitida `dentistry → customers`, solo desde `infrastructure/adapters.py` mediante fachada/DTO administrativos (`get_customers_administrative`, `search_customer_ids`). Nacimiento/responsable e historial administrativo viven en Customers, con API separada para preservar contratos existentes. `CompanyClinicalPermission` compone empresa/módulos y política clínica explícita; solo admin en v1 por decisión del usuario. Registrar un profesional en Personal no crea cuenta ni acceso. Archivo preserva historia; confirmaciones/enmiendas y capacidades odontológicas posteriores no se implementan aquí. Ver `ADR-perfil-odontologico-pacientes-identidad-y-acceso.md`.

> **Nota (PB-ODO-002):** `dentistry` suma el agregado `Evaluation` (odontograma por pieza FDI y superficie): foto completa, borrador → confirmada inmutable, corrección por nueva evaluación enlazada con motivo, catálogo clínico como datos de dominio (provisional hasta validación clínica) y nueva dependencia permitida `dentistry → personnel` solo por fachada pública desde `infrastructure/adapters.py`. No toca proformas ni cobros. Ver `ADR-registrar-diagnostico-odontograma-inicial-modelo-de-evaluaciones.md`.

La arquitectura recomendada es:

```text
Monolito modular
+
DDD pragmático
+
módulos por capacidad de negocio
+
Django REST Framework
+
Angular
+
PostgreSQL
```

Bounded Contexts del MVP:

```text
Catalog
Customers
Sales
Expenses
Reporting
```

Posteriormente:

```text
Production
Inventory
Suppliers
Marketing
Integrations
Accounting
```

El sistema debe comenzar resolviendo las necesidades reales del emprendimiento y evolucionar gradualmente hacia un SaaS genérico para pequeños negocios.

> **Nota (Compras › Proveedores, PB-COM-001):** `backend/modules/purchases/` es el bounded context de Compras; hoy solo contiene el agregado `Supplier` (tabla `purchases_supplier`, `company_id` sin FK, `required_modules = ('purchases',)`, API `/api/suppliers/`). No depende de otros módulos de negocio. Expone la fachada `services.py` (`get_supplier_for_purchase`, `list_active_suppliers`) para las compras futuras, que aplicarán la regla «solo proveedores activos en compras nuevas» y conservarán el proveedor de las históricas. Ver `docs/adr/ADR-gestionar-proveedores-modulo-proveedores.md`.

> **Nota (Compras › Compras en borrador, PB-COM-002):** `purchases` suma el agregado `Purchase` con sus líneas `PurchaseItem` (`purchases_purchase`, `purchases_purchase_item`; `company_id` solo en la raíz, `supplier_id` y `product_id` sin FK). Estado solo `draft`, por métodos del agregado (`create`, `update`); `subtotal`/`total` se derivan (cantidad × precio redondeado a 2 decimales, mitad hacia arriba) y no se aceptan del cliente; sin impuestos ni descuentos. La línea guarda un snapshot de nombre y unidad que se conserva al editar el borrador. La regla de proveedor activo y de producto activo (solo para líneas nuevas) vive en la capa de aplicación (`CreatePurchase`/`UpdatePurchase`) y junta errores de cabecera y de cada línea (`{campo: [...], items: [{...}]}`). Compras lee Catálogo solo por el puerto `ProductCatalog` y su adaptador (`infrastructure/adapters.py`) sobre `catalog.services.get_products_for_purchase`; `ALLOWED_DEPENDENCIES['purchases'] = {'catalog'}`. API `/api/purchases/` (`GET`/`POST`, `GET`/`PATCH /{id}/`, filtro `supplier_id`). Guardar no toca Inventario ni Gastos. Ver `docs/adr/ADR-compras-borrador-crear-editar-modelo-compra-borrador.md` y `...-contrato-api-e-integracion-catalogo.md`.

> **Nota (Compras y productos comprables, PB-COM-002 + PB-CAT-001):** `catalog.services.ProductForPurchase` es un único DTO (`id, name, active, can_buy, unit_abbreviation, allows_fractions`) con `get_product_for_purchase` y `get_products_for_purchase`. Compras solo acepta líneas nuevas con productos activos y comprables (regla en `CreatePurchase`/`UpdatePurchase`, no en la fachada); el selector pide `can_buy=true`.

> **Nota (Compras › Confirmar y cancelar, PB-COM-003):** `PurchaseStatus` suma `confirmed` y `cancelled`; las transiciones son `Purchase.confirm(now, supplier_active)` y `Purchase.cancel(reason, now)`. `reception_status` y `payment_status` son atributos preparatorios (`not_received`/`unpaid`) que moverán las tasks de recepción y pago; `cancel` se bloquea si alguno indica actividad. La idempotencia (confirmar una confirmada, cancelar una cancelada) y la regla de proveedor activo viven en `ConfirmPurchase`/`CancelPurchase` (bloqueo de fila). API: `POST /api/purchases/{id}/confirm/` y `/cancel/` (`reason`), y el detalle suma `reference`, estados, `confirmed_at`, `cancelled_at`, `cancellation_reason` y `allowed_actions`. Migración `0003_purchase_lifecycle`. No toca Inventario ni Gastos. Ver `docs/adr/ADR-confirmar-cancelar-compras-ciclo-de-vida-y-contrato.md`.

> **Nota (Compras › Recepciones, PB-COM-004):** `purchases` suma el agregado `Receipt` (`purchases_receipt`, `purchases_receipt_item`; `purchase_id` y `purchase_item_id` por UUID, sin FK, porque la compra recrea sus líneas al guardar). Nace de `Purchase.receive(...)`, que exige compra `confirmed`, valida fecha (no futura), cantidades (> 0, 3 decimales, enteras según unidad, sin superar el pendiente) y recalcula `reception_status` (`partial`/`received`), independiente del pago; el acumulado lo lee la aplicación del repositorio bajo el bloqueo de la compra. `allowed_actions` suma `receive`. Primera dependencia `purchases → inventory` (opcional, solo por `inventory.services` desde `StockEntryAdapter`): con Inventario habilitado, `RegisterReception` da entrada (`purchase_receipt`) a los productos que controlan stock en el almacén elegido, dentro de la misma transacción (todo o nada) e idempotente por `receipt_id` del cliente. API: `GET /api/purchases/{id}/reception-form/`, `GET`/`POST /receipts/`, `GET /receipts/{rid}/`; el detalle de compra suma `received_quantity`/`pending_quantity` por línea. Migración `0004_receipts`. Revertir recepciones queda fuera. Ver `docs/adr/ADR-compras-recepciones-parciales-completas-*.md`.

> **Nota (Compras › Pagos y saldo, PB-COM-005):** `purchases` suma la entidad `Payment` (`purchases_payment`; `purchase_id` por UUID, sin FK, con `CheckConstraint(amount > 0)`) que nace de `Purchase.register_payment(...)`: exige compra `confirmed`, monto positivo con 2 decimales que no supere el saldo (`total − Σ pagos confirmados`), método (`PaymentMethod`, códigos propios del módulo) y fecha no futura, y recalcula `payment_status` (`partial`/`paid`). El acumulado lo lee `RegisterPayment` tras bloquear la compra (`select_for_update`), por lo que dos pagos simultáneos no superan el saldo; idempotente por `payment_id` del cliente. `allowed_actions` suma `pay`; una compra con total 0 no admite pagos. Sin dependencias nuevas entre módulos (no toca Inventario ni Gastos). API: `GET`/`POST /api/purchases/{id}/payments/`; el detalle suma `paid_total` y `balance`. Migración `0006_payments`. Anular o reembolsar pagos queda fuera. Ver `docs/adr/ADR-compras-registrar-pagos-saldo-modelo-saldo-y-contrato.md`.


## Personal (PB-PER-001)
`modules/personnel` posee perfiles profesionales y especialidades. Usuario y especialidades son opcionales; user_id no nulo es único incluso con el profesional inactivo (decisión explícita del usuario). El perfil no modifica permisos ni requiere login. company_id de sesión en repositorios; autoría separada del vínculo; sin borrado físico. Módulo opcional `personnel`, sin Agenda/Sucursales, gate existente. Identidad se valida por puerto con adaptador neutral `shared/identity.py` (get_user_model, empresa obligatoria), nunca importando accounts desde negocio. No añade dependencias entre contextos de negocio; actualizar mapa en test_boundaries. Integración de citas futuras se realizará con Agenda. Ver ADR-registrar-profesionales-y-especialidades-contexto-personal y PLAN v2.

> **Nota (proformas odontológicas):** `dentistry` incorpora el agregado `DentalProforma` (copia adaptada de la proforma de `quotations`, con pieza dental por línea y paciente propio), con tablas `dentistry_proforma*`, numeración `ODO-NNNNNN` y API bajo `/api/dentistry/`. Nueva dependencia permitida `dentistry → service_catalog`, solo por `get_service_for_new_use` desde `infrastructure/adapters.py`. La duplicación con `quotations` es deliberada (ver `ADR-proformas-odontologicas-con-pieza-dental-agregado-propio-en-odontologia.md`).

> **Nota (PB-ODO-003, servicio por diagnóstico):** `dentistry` sumó (retirada en v4) la configuración por empresa `ServiceDefault` (servicio predeterminado y alternativas por condición del odontograma; tablas `dentistry_service_default*`, API `service-defaults/`) y sugerencias de ítems del plan desde los hallazgos de una evaluación. El ítem guarda el vínculo al hallazgo por clave natural `pieza|condición|superficies` (las enmiendas copian hallazgos con id nuevo), el plan recuerda las sugerencias descartadas y la sincronización con una evaluación enmendada solo opera sobre borradores, sin tocar ítems heredados ni proformas presentadas. Confirmar un plan exige evaluación de referencia. Sin dependencias nuevas entre módulos. Ver `ADR-precargar-servicios-desde-hallazgos-servicio-por-condicion-y-sugerencias.md`.

> **Nota (PB-ODO-003 v2, catálogo de diagnósticos):** `dentistry` suma el catálogo por empresa `dentistry_diagnosis` (pieza + condición + superficies + texto normalizado, servicio opcional; API `diagnoses/` con importación CSV síncrona). El hallazgo guarda solo el texto: la correspondencia se calcula por clave, sin FK. El servicio sugerido en el plan se resuelve por diagnóstico (en v2 con respaldo por la regla de la condición, retirado en v4). La fachada `service_catalog.services` suma `active_services_by_names` y, en v3, `create_service`; `personnel.services` suma `ensure_specialties` (la importación crea servicios y especialidades faltantes, sin modificar existentes). Ver `ADR-precargar-servicios-desde-hallazgos-catalogo-de-diagnosticos.md`.

> **Nota (PB-ODO-003 v4, diagnóstico como única fuente):** se retira la configuración por condición (API `service-defaults/`, caso de uso y pantalla); el servicio sugerido sale solo del catálogo de diagnósticos. La migración `0011_remove_service_defaults` elimina los modelos `ServiceDefault*` y sus tablas (creadas en `0009` dentro del mismo PR, nunca desplegadas). Ver `ADR-precargar-servicios-desde-hallazgos-diagnostico-unica-fuente.md`.

> **Nota (pagos de servicios → libro, PB-COB-002):** `receivables` consume `accounting` solo desde `infrastructure/adapters.py` (`PaymentLedgerAdapter`, puerto `PaymentLedger` en `CollectionService`). Con `accounting` habilitado, cada pago de proforma crea una entrada `SERVICE` (`origin_id` = pago, `origin_document_ref` = número de proforma, CB) en la misma transacción; sin cuenta o con fallo contable responde 409 con `code` y no persiste nada. Sin migraciones. Ver `docs/adr/ADR-pagos-servicios-libro-entradas-puerto-y-atomicidad.md`.

> **Nota (regularización de pagos históricos, PB-ACC-004):** `accounting` pasa a depender de `{sales, receivables}`, solo por sus fachadas `services` (`list_historical_payments`, solo lectura, incluye pagos de pedidos cancelados) y solo desde `accounting/infrastructure/adapters.py`; `sales`/`receivables` siguen consumiendo `accounting.services` para sus cobros nuevos (no hay ciclo de importación). El comando `python manage.py regularize_ledger` (`accounting/management/commands/`) previsualiza por defecto y con `--apply --executed-by` crea solo las entradas faltantes con mapeo histórico explícito (`--mapping`, reglas por rango de fecha efectiva; nunca cuenta por defecto), conserva el autor original y registra aparte `regularized_at/regularized_by_name` (migración `accounting/0003`). Las entradas existentes distintas se informan (conflicto / diferencia de destino) sin modificarse; bloqueo advisory por empresa y unicidad del libro evitan duplicados. También se expone por API admin (`POST /api/accounting/regularization/preview/` y `.../apply/`, empresa de la sesión, `confirm: true` obligatorio al aplicar, ejecutor = usuario autenticado) y por la pantalla Contabilidad → «Regularizar pagos históricos» (`features/accounting/pages/regularization`); el resumen se comparte en `accounting/application/regularization_summary.py`. Ver `docs/adr/ADR-conciliar-regularizar-pagos-historicos-comando-y-fuentes.md` y `docs/design/DDR-conciliar-regularizar-pagos-historicos-pantalla-regularizacion.md`.

> **Nota (períodos fiscales, CONT-10):** `accounting` guarda por empresa los **períodos fiscales** (`accounting_fiscal_period`, migración `0009`): rango inclusivo `[inicio, fin]`, nombre único sin distinguir mayúsculas, estado `OPEN`/`CLOSED`; agregado `accounting/domain/fiscal_period.py` (un cerrado no cambia nombre ni límites; se reabre explícitamente). La no superposición por empresa se serializa con un bloqueo advisory transaccional por empresa (no hay `EXCLUDE`: evita `btree_gist`). API admin en `/api/accounting/fiscal-periods/` (alta, edición, `close/`, `reopen/`; 409 `period_overlap|period_closed|period_has_entries|period_invalid_state`), sin exigir el módulo habilitado. Contrato para el motor de asientos (CONT-02) en `accounting/services.py`: `lock_open_period(company_id, fecha)` (exige transacción; bloquea la fila del período con `FOR UPDATE`; `DateOutsideFiscalPeriod` / `FiscalPeriodClosed`) y `period_for`; cerrar toma el mismo bloqueo, así no queda un asiento posterior al cierre. Los cobros del libro de entradas (`record_entry`) no exigen período. El puerto `PeriodUsage` (cambio de límites vs. asientos existentes) tiene hoy un adaptador sin asientos que CONT-02 reemplaza. Ver `docs/adr/ADR-periodos-fiscales-por-empresa-agregado-y-bloqueo.md` y `docs/design/DDR-periodos-fiscales-por-empresa-pestana-periodos-fiscales.md`.

> **Nota (motor de asientos de partida doble, CONT-02):** `accounting` guarda por empresa **asientos** (`accounting_journal_entry`, cabecera) y sus **líneas** (`accounting_journal_line`), migración `0010`; agregado `accounting/domain/journal.py` (≥ 2 cuentas distintas, Debe **o** Haber positivo por línea, Σ Debe = Σ Haber > 0 en `Decimal`; inmutable: solo `post` y `reverse`). Fachada en `accounting/services.py`: `post_journal_entry` (dentro de la transacción del llamante; valida cuentas activas, clasificadas y de una sola moneda, y `lock_open_period`; automático e idempotente por `(empresa, origin_kind, origin_id)` con único parcial en base, `JournalConflict` si el reintento trae otros datos), `reverse_journal_entry` (contra-asiento completo vinculado al original, motivo y fecha explícita en período abierto, una sola vez bajo `FOR UPDATE`, usa las cuentas originales aunque estén deshabilitadas), `get_journal_entry` y `journal_balances`. Convive con el libro de entradas (`record_entry`) sin doble contabilización: el motor rechaza un origen ya presente en `accounting_entry` (`origin_in_legacy_ledger`) y ninguno de los dos libros escribe en el otro; los módulos migran por origen en sus tarjetas. `JournalPeriodUsage` reemplaza al adaptador provisional del puerto `PeriodUsage` (cambio de límites vs. asientos reales). Sin endpoints HTTP (CONT-11). Ver `docs/adr/ADR-motor-central-asientos-partida-doble-modelo-y-contrato.md`.

> **Nota (Producción › Recetas, DORE-PROD-001):** `backend/modules/production/` es el bounded context de Producción (clave de módulo `production`, requiere Catálogo e Inventario, no habilitado por defecto). Contiene los agregados `Recipe` (con sus ingredientes) y `ProductionOrder` (`production_recipe`, `production_recipe_ingredient`; `company_id` solo en la raíz; producto y unidad como UUID sin FK). Nombre único por empresa sin distinguir mayúsculas; no se borra, solo se activa/desactiva. Producción lee Catálogo únicamente por el puerto `ProductCatalog` y su adaptador sobre `catalog.services.get_products_for_production` (`ALLOWED_DEPENDENCIES['production'] = {'catalog'}`). El ingrediente guarda la unidad base de su producto (sin conversiones, como Inventario) y las fracciones se validan según esa unidad. API `/api/recipes/` (`GET`/`POST`, `GET`/`PUT /{id}/`, `POST /{id}/activate|deactivate/`). Las órdenes de producción (DORE-PROD-003) copian la receta al crearse (`ProductionOrder`, `production_order*`, número correlativo por empresa; Borrador → En preparación; API `/api/production-orders/`) y leen almacenes de Inventario solo por `inventory.services` (`ALLOWED_DEPENDENCIES['production'] = {'catalog', 'inventory'}`; el módulo requiere Inventario). Crear e iniciar no mueven existencias; **Pasar a refrigeración** (DORE-PROD-004, `POST /api/production-orders/{id}/refrigerate/`) corre en una sola transacción: salidas de los ingredientes reales (`inventory.record_outputs`), lote en refrigeración con la entrada del granel (`inventory.create_lot`) y, si Costeo está habilitado y valorado, costo consumido y promedio de la entrada (`costing.services`; `ALLOWED_DEPENDENCIES['production']` suma `costing`, que sigue siendo opcional). Ver `docs/adr/ADR-gestionar-recetas-produccion-modulo-production.md`, `docs/adr/ADR-crear-iniciar-orden-receta-agregado-orden-produccion.md` y `docs/adr/ADR-registrar-produccion-refrigeracion-transaccion-y-costo.md`.

> **Nota (lotes de inventario, DORE-PROD-002):** `inventory` guarda **lotes** (`inventory_stock_lot`: producto, almacén, código `L-YYYYMMDD-NNNN` correlativo por empresa y período fiscal, estado `refrigerating`/`released`) y el movimiento gana `lot_id` (nulo = stock sin lote), migración `0004`. El saldo de un lote sale de sus movimientos; **disponible para empaque** = físico si está liberado, 0 si está en refrigeración. Una salida sin lote solo consume el stock sin lote; una salida con lote exige lote liberado y saldo, y un lote nunca queda negativo (tampoco con la política de stock negativo). Se extienden `RecordMovement`/`RecordOutputs`/reversiones (saldo consumible en el repositorio) en vez de crear otro registrador. Fachada: `create_lot`, `release_lot`, `get_lot`, `list_lots_for_product` y `record_movement(lot_id=)`; API de solo lectura `GET /api/stock-lots/` y `/<id>/`. Nueva dependencia permitida `inventory → accounting` (solo fachada y desde `inventory/infrastructure/adapters.py`) para numerar por período fiscal con el helper compartido `shared/fiscal_numbering.py::allocate_period_number`, que también usan ya `sales` y `purchases` (sin cambios de esquema). Ver `docs/adr/ADR-lotes-disponibilidad-inventario-modelo-lotes.md` y `docs/design/DDR-lotes-disponibilidad-inventario-pantalla-lotes.md`.

> **Nota (Producción › Liberar lote, DORE-PROD-005):** `POST /api/production-orders/{id}/release/` pasa la orden de **En refrigeración** a **Listo para empacar** (`ProductionOrder.release`, estado `ready_to_pack`, quién/cuándo en `released_*`) y libera el lote por `inventory.services.release_lot` en la misma transacción (sin movimientos: el físico no cambia y el disponible pasa a igualarlo; idempotente). El mínimo de horas desde `entered_at` es el ajuste por empresa `production.min_refrigeration_hours` (tipo nuevo `integer`, 0–720, inicial 12) que Producción lee por el puerto `ReleasePolicy` (adaptador `ModularityReleasePolicy` sobre `modularity.services.get_production_settings`); nueva dependencia permitida `production → modularity` (solo fachada de lectura). Antes del mínimo el backend responde 409 `release_too_early` con `releasable_from`. Ver `docs/adr/ADR-liberar-lote-despues-refrigeracion-minimo-y-liberacion.md`.
