import { tr } from '../../../core/i18n/translate';
import { HttpClient, HttpErrorResponse, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, catchError, map, throwError } from 'rxjs';
import { environment } from '../../../../environments/environment';
import { Page } from '../../../shared/models/page';
import {
  HeaderField,
  ItemErrors,
  ItemField,
  Purchase,
  PurchaseApiError,
  PurchaseDto,
  PurchaseFieldErrors,
  PurchaseInput,
  PurchaseItemDto,
  PurchaseItem,
  PurchaseListParams,
  PurchaseSummary,
  PurchaseSummaryDto,
} from '../models/purchase';

/** El servidor entrega el precio unitario con 4 decimales ("10.0000"); se muestra con 2 salvo que haya más ("33.3333"). */
export function trimUnitPrice(value: string): string {
  return value.replace(/(\.\d\d\d?)0+$/, '$1').replace(/(\.\d\d)0$/, '$1');
}

export const NETWORK_ERROR_MESSAGE = (): string => tr('CUSTOMERS.CUSTOMERS_API_SERVICE.NO_SE_PUDO_CONECTAR_CON');
export const NOT_FOUND_MESSAGE = (): string => tr('PURCHASES.PURCHASES_API_SERVICE.COMPRA_NO_ENCONTRADA');
export const NOT_EDITABLE_MESSAGE = (): string => tr('PURCHASES.PURCHASE_FORM.LA_COMPRA_YA_NO_ADMITE');
export const GENERIC_ERROR_MESSAGE = (): string => tr('CUSTOMERS.CUSTOMERS_API_SERVICE.OCURRIO_UN_ERROR_INESPERADO_INTENTALO');
export const VALIDATION_ERROR_MESSAGE = (): string => tr('CUSTOMERS.CUSTOMERS_API_SERVICE.REVISA_LOS_DATOS_INGRESADOS');

const HEADER_FIELDS: Readonly<Record<string, HeaderField>> = {
  supplier_id: 'supplierId',
  purchase_date: 'purchaseDate',
  external_reference: 'externalReference',
  notes: 'notes',
};
const ITEM_FIELDS: Readonly<Record<string, ItemField>> = {
  product_id: 'productId',
  quantity: 'quantity',
  unit_price: 'unitPrice',
};

function toItem(dto: PurchaseItemDto): PurchaseItem {
  return {
    id: dto.id,
    productId: dto.product_id,
    productName: dto.product_name,
    unitAbbreviation: dto.unit_abbreviation,
    quantity: dto.quantity,
    unitPrice: trimUnitPrice(dto.unit_price),
    subtotal: dto.subtotal,
    receivedQuantity: dto.received_quantity,
    pendingQuantity: dto.pending_quantity,
  };
}

function toPurchase(dto: PurchaseDto): Purchase {
  return {
    id: dto.id,
    supplier: dto.supplier,
    purchaseDate: dto.purchase_date,
    externalReference: dto.external_reference,
    notes: dto.notes,
    status: dto.status,
    currency: dto.currency,
    editable: dto.editable,
    reference: dto.reference,
    fiscalPeriod: dto.fiscal_period,
    receptionStatus: dto.reception_status,
    paymentStatus: dto.payment_status,
    confirmedAt: dto.confirmed_at,
    cancelledAt: dto.cancelled_at,
    cancellationReason: dto.cancellation_reason,
    allowedActions: dto.allowed_actions,
    items: dto.items.map(toItem),
    total: dto.total,
    paidTotal: dto.paid_total,
    balance: dto.balance,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
  };
}

function toSummary(dto: PurchaseSummaryDto): PurchaseSummary {
  return {
    id: dto.id,
    purchaseDate: dto.purchase_date,
    supplier: dto.supplier,
    externalReference: dto.external_reference,
    total: dto.total,
    currency: dto.currency,
    status: dto.status,
    itemsCount: dto.items_count,
    reference: dto.reference,
    fiscalPeriod: dto.fiscal_period,
    receptionStatus: dto.reception_status,
    paymentStatus: dto.payment_status,
    paidTotal: dto.paid_total,
    balance: dto.balance,
  };
}

function toBody(input: Partial<PurchaseInput>): Record<string, unknown> {
  const body: Record<string, unknown> = {};
  if (input.supplierId !== undefined) body['supplier_id'] = input.supplierId;
  if (input.purchaseDate !== undefined) body['purchase_date'] = input.purchaseDate;
  if (input.externalReference !== undefined) body['external_reference'] = input.externalReference;
  if (input.notes !== undefined) body['notes'] = input.notes;
  if (input.items !== undefined) {
    body['items'] = input.items.map((item) => ({
      product_id: item.productId,
      quantity: item.quantity,
      unit_price: item.unitPrice,
    }));
  }
  return body;
}

function messages(value: unknown): string | undefined {
  return Array.isArray(value) && value.length ? value.map(String).join(' ') : undefined;
}

/** Errores 400: cabecera por campo y un objeto por línea (`items: [{}, {quantity: [...]}]`). */
export function toFieldErrors(body: unknown): PurchaseFieldErrors {
  const errors: PurchaseFieldErrors = { header: {}, items: [] };
  if (!body || typeof body !== 'object') return errors;
  const record = body as Record<string, unknown>;
  for (const [api, field] of Object.entries(HEADER_FIELDS)) {
    const message = messages(record[api]);
    if (message) errors.header[field] = message;
  }
  const items = record['items'];
  if (Array.isArray(items) && items.some((line) => typeof line === 'string')) {
    errors.itemsMessage = items.map(String).join(' ');
  } else if (Array.isArray(items)) {
    errors.items = items.map((line): ItemErrors => {
      const lineErrors: ItemErrors = {};
      if (line && typeof line === 'object') {
        for (const [api, field] of Object.entries(ITEM_FIELDS)) {
          const message = messages((line as Record<string, unknown>)[api]);
          if (message) lineErrors[field] = message;
        }
      }
      return lineErrors;
    });
  }
  return errors;
}

function toApiError(err: HttpErrorResponse): PurchaseApiError {
  if (err.status === 0) return new PurchaseApiError(NETWORK_ERROR_MESSAGE(), 0);
  if (err.status === 400) {
    return new PurchaseApiError(VALIDATION_ERROR_MESSAGE(), 400, toFieldErrors(err.error));
  }
  if (err.status === 404) return new PurchaseApiError(NOT_FOUND_MESSAGE(), 404);
  if (err.status === 409) return new PurchaseApiError(NOT_EDITABLE_MESSAGE(), 409);
  return new PurchaseApiError(GENERIC_ERROR_MESSAGE(), err.status);
}

/** Texto legible de un 400 de confirmar/cancelar: une todos los mensajes (`reason`, `items`, `supplier_id`). */
function actionValidationMessage(body: unknown): string {
  if (!body || typeof body !== 'object') return VALIDATION_ERROR_MESSAGE();
  const parts = Object.values(body as Record<string, unknown>).flatMap((value) =>
    Array.isArray(value) ? value.filter((v): v is string => typeof v === 'string') : [],
  );
  return parts.length ? parts.join(' ') : VALIDATION_ERROR_MESSAGE();
}

/** Errores de las acciones de ciclo de vida: el 409 trae el motivo en `detail`. */
function toActionError(err: HttpErrorResponse): PurchaseApiError {
  if (err.status === 400) return new PurchaseApiError(actionValidationMessage(err.error), 400);
  if (err.status === 409) {
    const body = err.error as { detail?: unknown; code?: unknown; period?: unknown } | null;
    return new PurchaseApiError(
      typeof body?.detail === 'string' ? body.detail : NOT_EDITABLE_MESSAGE(),
      409,
      { header: {}, items: [] },
      typeof body?.code === 'string' ? body.code : '',
      typeof body?.period === 'string' ? body.period : '',
    );
  }
  return toApiError(err);
}

@Injectable({
  providedIn: 'root',
})
export class PurchasesApiService {
  private http = inject(HttpClient);
  private readonly baseUrl = `${environment.apiUrl}/purchases/`;

  list(params: PurchaseListParams = {}): Observable<Page<PurchaseSummary>> {
    let httpParams = new HttpParams();
    if (params.supplierId) httpParams = httpParams.set('supplier_id', params.supplierId);
    if (params.dateFrom) httpParams = httpParams.set('date_from', params.dateFrom);
    if (params.dateTo) httpParams = httpParams.set('date_to', params.dateTo);
    if (params.status) httpParams = httpParams.set('status', params.status);
    if (params.receptionStatus) httpParams = httpParams.set('reception_status', params.receptionStatus);
    if (params.paymentStatus) httpParams = httpParams.set('payment_status', params.paymentStatus);
    if (params.search) httpParams = httpParams.set('q', params.search);
    if (params.page !== undefined) httpParams = httpParams.set('page', String(params.page));
    if (params.pageSize !== undefined) httpParams = httpParams.set('page_size', String(params.pageSize));
    return this.http.get<Page<PurchaseSummaryDto>>(this.baseUrl, { params: httpParams }).pipe(
      map((page): Page<PurchaseSummary> => ({ ...page, results: page.results.map(toSummary) })),
      catchError((err: HttpErrorResponse) => throwError(() => toApiError(err))),
    );
  }

  get(id: string): Observable<Purchase> {
    return this.request(this.http.get<PurchaseDto>(`${this.baseUrl}${id}/`));
  }

  create(input: PurchaseInput): Observable<Purchase> {
    return this.request(this.http.post<PurchaseDto>(this.baseUrl, toBody(input)));
  }

  update(id: string, input: Partial<PurchaseInput>): Observable<Purchase> {
    return this.request(this.http.patch<PurchaseDto>(`${this.baseUrl}${id}/`, toBody(input)));
  }

  /** Confirma el borrador: lo bloquea; repetirlo devuelve la compra sin cambios. */
  confirm(id: string): Observable<Purchase> {
    return this.request(this.http.post<PurchaseDto>(`${this.baseUrl}${id}/confirm/`, {}), toActionError);
  }

  cancel(id: string, reason: string): Observable<Purchase> {
    return this.request(this.http.post<PurchaseDto>(`${this.baseUrl}${id}/cancel/`, { reason }), toActionError);
  }

  private request(
    source: Observable<PurchaseDto>,
    toError: (err: HttpErrorResponse) => PurchaseApiError = toApiError,
  ): Observable<Purchase> {
    return source.pipe(
      map(toPurchase),
      catchError((err: HttpErrorResponse) => throwError(() => toError(err))),
    );
  }
}
