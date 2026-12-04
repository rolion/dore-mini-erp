import { provideTestTranslations } from '../../../core/i18n/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';

import { Purchase, PurchaseApiError, PurchaseDto, PurchaseSummaryDto } from '../models/purchase';
import { makePurchase } from '../testing/purchase-fixtures';
import {
  GENERIC_ERROR_MESSAGE,
  NETWORK_ERROR_MESSAGE,
  NOT_EDITABLE_MESSAGE,
  NOT_FOUND_MESSAGE,
  trimUnitPrice,
  PurchasesApiService,
  VALIDATION_ERROR_MESSAGE,
  toFieldErrors,
} from './purchases-api.service';

const DTO: PurchaseDto = {
  id: 'c-1',
  supplier: { id: 's-1', name: 'Distribuidora Sur', active: true },
  purchase_date: '2026-10-29',
  external_reference: 'F-100',
  notes: 'Entrega el martes',
  status: 'draft',
  currency: 'BOB',
  editable: true,
  reference: 'COM-1A2B3C4D',
  number: null,
  fiscal_period: null,
  reception_status: 'not_received',
  payment_status: 'unpaid',
  confirmed_at: null,
  cancelled_at: null,
  cancellation_reason: '',
  allowed_actions: ['edit', 'confirm', 'cancel'],
  items: [
    {
      id: 'i-1',
      product_id: 'p-1',
      product_name: 'Harina',
      unit_abbreviation: 'kg',
      quantity: '2.500',
      unit_price: '10.00',
      subtotal: '25.00',
      received_quantity: '0.000',
      pending_quantity: '2.500',
    },
  ],
  total: '25.00',
  paid_total: '0.00',
  balance: '25.00',
  created_at: '2026-10-29T10:00:00Z',
  updated_at: '2026-10-29T11:00:00Z',
};

const INPUT = {
  supplierId: 's-1',
  purchaseDate: '2026-10-29',
  externalReference: 'F-100',
  notes: '',
  items: [{ productId: 'p-1', quantity: '2.5', unitPrice: '10.00' }],
};

describe('PurchasesApiService', () => {
  let service: PurchasesApiService;
  let http: HttpTestingController;

  beforeEach(() => {
    TestBed.configureTestingModule({ providers: [...provideTestTranslations(), provideHttpClient(), provideHttpClientTesting()] });
    service = TestBed.inject(PurchasesApiService);
    http = TestBed.inject(HttpTestingController);
  });

  afterEach(() => http.verify());

  it('lists purchases with the supplier filter and paging, mapping the rows', () => {
    const row: PurchaseSummaryDto = {
      id: 'c-1',
      purchase_date: '2026-10-29',
      supplier: { id: 's-1', name: 'Sur' },
      external_reference: '',
      total: '25.00',
      currency: 'BOB',
      status: 'draft',
      items_count: 2,
      reference: 'COM-1A2B3C4D',
      number: null,
      fiscal_period: null,
      reception_status: 'partial',
      payment_status: 'unpaid',
      paid_total: '0.00',
      balance: '25.00',
    };
    let count = -1;
    let first = '';
    let tracking = '';
    service
      .list({
        supplierId: 's-1',
        dateFrom: '2026-10-01',
        dateTo: '2026-10-31',
        status: 'confirmed',
        receptionStatus: 'received',
        paymentStatus: 'pending',
        search: 'FAC',
        page: 2,
        pageSize: 10,
      })
      .subscribe((page) => {
        count = page.count;
        first = `${page.results[0].supplier.name}/${page.results[0].itemsCount}/${page.results[0].purchaseDate}`;
        const r = page.results[0];
        tracking = `${r.reference}/${r.receptionStatus}/${r.paymentStatus}/${r.paidTotal}/${r.balance}`;
      });
    const req = http.expectOne((r) => r.url.endsWith('/purchases/'));
    expect(req.request.params.get('date_from')).toBe('2026-10-01');
    expect(req.request.params.get('date_to')).toBe('2026-10-31');
    expect(req.request.params.get('status')).toBe('confirmed');
    expect(req.request.params.get('reception_status')).toBe('received');
    expect(req.request.params.get('payment_status')).toBe('pending');
    expect(req.request.params.get('q')).toBe('FAC');
    expect(req.request.params.get('supplier_id')).toBe('s-1');
    expect(req.request.params.get('page')).toBe('2');
    expect(req.request.params.get('page_size')).toBe('10');
    req.flush({ count: 1, next: null, previous: null, results: [row] });
    expect(count).toBe(1);
    expect(first).toBe('Sur/2/2026-10-29');
    expect(tracking).toBe('COM-1A2B3C4D/partial/unpaid/0.00/25.00');
  });

  it('maps the detail from snake_case', () => {
    let result = makePurchase();
    service.get('c-1').subscribe((purchase) => (result = purchase));
    http.expectOne((r) => r.url.endsWith('/purchases/c-1/')).flush(DTO);
    expect(result).toEqual(makePurchase());
  });

  it('sends amounts as text and never sends a total (AC-05)', () => {
    service.create(INPUT).subscribe();
    const req = http.expectOne((r) => r.url.endsWith('/purchases/'));
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual({
      supplier_id: 's-1',
      purchase_date: '2026-10-29',
      external_reference: 'F-100',
      notes: '',
      items: [{ product_id: 'p-1', quantity: '2.5', unit_price: '10.00' }],
    });
    req.flush(DTO);
  });

  it('patches only what it is given', () => {
    service.update('c-1', { notes: 'x' }).subscribe();
    const req = http.expectOne((r) => r.url.endsWith('/purchases/c-1/'));
    expect(req.request.method).toBe('PATCH');
    expect(req.request.body).toEqual({ notes: 'x' });
    req.flush(DTO);
  });

  it('maps header and per-line validation errors (AC-03)', () => {
    let error: PurchaseApiError | undefined;
    service.create(INPUT).subscribe({ error: (e: PurchaseApiError) => (error = e) });
    http.expectOne((r) => r.url.endsWith('/purchases/')).flush(
      {
        supplier_id: ['Selecciona un proveedor activo.'],
        items: [{}, { quantity: ['La cantidad debe ser mayor a cero.'], unit_price: ['No negativo.'] }],
      },
      { status: 400, statusText: 'Bad Request' },
    );
    expect(error?.status).toBe(400);
    expect(error?.message).toBe(VALIDATION_ERROR_MESSAGE());
    expect(error?.fieldErrors.header.supplierId).toBe('Selecciona un proveedor activo.');
    expect(error?.fieldErrors.items).toEqual([{}, { quantity: 'La cantidad debe ser mayor a cero.', unitPrice: 'No negativo.' }]);
  });

  it('reads a general message of items (too many lines)', () => {
    const errors = toFieldErrors({ items: ['Una compra admite como máximo 200 líneas.'] });
    expect(errors.items).toEqual([]);
    expect(errors.itemsMessage).toBe('Una compra admite como máximo 200 líneas.');
  });

  it('maps network, 404, 409 and unexpected errors', () => {
    const cases: [number, string][] = [
      [0, NETWORK_ERROR_MESSAGE()],
      [404, NOT_FOUND_MESSAGE()],
      [409, NOT_EDITABLE_MESSAGE()],
      [500, GENERIC_ERROR_MESSAGE()],
    ];
    for (const [status, message] of cases) {
      let error: PurchaseApiError | undefined;
      service.get('c-1').subscribe({ error: (e: PurchaseApiError) => (error = e) });
      const req = http.expectOne((r) => r.url.endsWith('/purchases/c-1/'));
      if (status === 0) {
        req.error(new ProgressEvent('error'));
      } else {
        req.flush({}, { status, statusText: 'x' });
      }
      expect(error?.message).withContext(String(status)).toBe(message);
      expect(error?.status).toBe(status);
    }
  });

  it('maps the fiscal period of a numbered purchase (API-01)', () => {
    let result: Purchase | undefined;
    service.confirm('c-1').subscribe((purchase) => (result = purchase));
    http.expectOne((r) => r.url.endsWith('/purchases/c-1/confirm/')).flush({
      ...DTO, status: 'confirmed', reference: 'NC-000001', number: 1,
      fiscal_period: { id: 'fp-1', name: 'Gestión 2026' },
    });
    expect(result?.reference).toBe('NC-000001');
    expect(result?.fiscalPeriod).toEqual({ id: 'fp-1', name: 'Gestión 2026' });
  });

  it('carries the code and the closed period name of a fiscal period 409 (UI-03)', () => {
    let error: PurchaseApiError | undefined;
    service.confirm('c-1').subscribe({ error: (e: PurchaseApiError) => (error = e) });
    http.expectOne((r) => r.url.endsWith('/purchases/c-1/confirm/')).flush(
      { code: 'fiscal_period_closed', detail: 'Cerrado.', period: 'Gestión 2026' },
      { status: 409, statusText: 'Conflict' });
    expect(error?.code).toBe('fiscal_period_closed');
    expect(error?.periodName).toBe('Gestión 2026');
    expect(error?.message).toBe('Cerrado.');
  });

  it('confirms with a POST and maps the lifecycle fields', () => {
    let result = makePurchase();
    service.confirm('c-1').subscribe((purchase) => (result = purchase));
    const req = http.expectOne((r) => r.url.endsWith('/purchases/c-1/confirm/'));
    expect(req.request.method).toBe('POST');
    req.flush({ ...DTO, status: 'confirmed', editable: false, confirmed_at: '2026-10-30T12:00:00Z', allowed_actions: ['cancel'] });
    expect(result.status).toBe('confirmed');
    expect(result.confirmedAt).toBe('2026-10-30T12:00:00Z');
    expect(result.allowedActions).toEqual(['cancel']);
  });

  it('cancels sending the reason', () => {
    service.cancel('c-1', 'Pedido duplicado').subscribe();
    const req = http.expectOne((r) => r.url.endsWith('/purchases/c-1/cancel/'));
    expect(req.request.method).toBe('POST');
    expect(req.request.body).toEqual({ reason: 'Pedido duplicado' });
    req.flush(DTO);
  });

  it('turns lifecycle 400 and 409 responses into readable messages', () => {
    const errors: PurchaseApiError[] = [];
    service.confirm('c-1').subscribe({ error: (e: PurchaseApiError) => errors.push(e) });
    http.expectOne((r) => r.url.endsWith('/confirm/')).flush(
      { items: ['La compra necesita al menos un producto.'], supplier_id: ['Selecciona un proveedor activo.'] },
      { status: 400, statusText: 'Bad Request' },
    );
    service.cancel('c-1', 'x').subscribe({ error: (e: PurchaseApiError) => errors.push(e) });
    http.expectOne((r) => r.url.endsWith('/cancel/')).flush(
      { detail: 'No se puede cancelar: la compra ya tiene recepciones o pagos registrados.' },
      { status: 409, statusText: 'Conflict' },
    );
    expect(errors[0].message).toBe('La compra necesita al menos un producto. Selecciona un proveedor activo.');
    expect(errors[1].status).toBe(409);
    expect(errors[1].message).toContain('recepciones o pagos');
  });
});

describe('trimUnitPrice (API-02)', () => {
  it('shows two decimals unless the price needs more', () => {
    expect(trimUnitPrice('10.0000')).toBe('10.00');
    expect(trimUnitPrice('16.5000')).toBe('16.50');
    expect(trimUnitPrice('33.3333')).toBe('33.3333');
    expect(trimUnitPrice('1.4280')).toBe('1.428');
    expect(trimUnitPrice('10.00')).toBe('10.00');
  });
});
