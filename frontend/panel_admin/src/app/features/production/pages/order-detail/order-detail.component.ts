import { BreakpointObserver } from '@angular/cdk/layout';
import { DatePipe, formatDate } from '@angular/common';
import { Component, DestroyRef, OnInit, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { NgbModal, NgbTooltip } from '@ng-bootstrap/ng-bootstrap';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
import { finalize, interval } from 'rxjs';
import Swal from 'sweetalert2';
import { tr } from '../../../../core/i18n/translate';
import { StatusBadgeComponent, StatusTone } from '../../../../shared/components/status-badge/status-badge.component';
import { MoneyPipe } from '../../../../shared/pipes/money.pipe';
import { OrderApiError, ProductionOrder, ProductionOrderIngredient, formatOrderNumber, fromScaled, toScaled } from '../../models/order';
import { formatQuantity, formatUnitCost } from '../../models/recipe';
import { OrdersApiService } from '../../services/orders-api.service';
import { PackDialogComponent } from '../../components/pack-dialog/pack-dialog.component';

/** Por debajo de 957 px el detalle pasa a filas «etiqueta | valor» y a tarjetas de ingredientes. */
export const COMPACT_QUERY = '(max-width: 956.98px)';

export interface OrderStep {
  key: string;
  label: string;
  /** ISO 8601 de la etapa alcanzada; `null` si aún no ocurre. */
  date: string | null;
  state: 'done' | 'current' | 'pending';
}

@Component({
  selector: 'app-order-detail',
  imports: [TranslatePipe, RouterLink, DatePipe, MoneyPipe, NgbTooltip, StatusBadgeComponent],
  templateUrl: './order-detail.component.html',
  styleUrl: './order-detail.component.scss',
})
export class OrderDetailComponent implements OnInit {
  private api = inject(OrdersApiService);
  private route = inject(ActivatedRoute);
  private destroyRef = inject(DestroyRef);
  private breakpoints = inject(BreakpointObserver);
  private modal = inject(NgbModal);
  /** Pantalla estrecha (< 957 px). */
  compact = false;
  order: ProductionOrder | null = null;
  loading = true;
  starting = false;
  error = '';
  actionError = '';
  success = '';
  releasing = false;
  recosting = false;
  /** Reloj del navegador, solo informativo: el servidor vuelve a validar el mínimo al liberar. */
  now = Date.now();
  readonly quantity = formatQuantity;
  readonly number = formatOrderNumber;

  ngOnInit(): void {
    this.breakpoints.observe(COMPACT_QUERY).pipe(takeUntilDestroyed(this.destroyRef)).subscribe(state => this.compact = state.matches);
    interval(30000).pipe(takeUntilDestroyed(this.destroyRef)).subscribe(() => this.now = Date.now());
    this.load();
  }

  load(): void {
    const id = this.route.snapshot.paramMap.get('id') ?? '';
    this.loading = true;
    this.error = '';
    this.api.get(id).pipe(finalize(() => this.loading = false), takeUntilDestroyed(this.destroyRef)).subscribe({
      next: order => this.order = order,
      error: (error: OrderApiError) => this.error = error.message,
    });
  }

  get statusKey(): string {
    const status = this.order?.status;
    return status === 'draft' ? 'PRODUCTION.ORDERS.STATUS.DRAFT'
      : status === 'refrigerating' ? 'PRODUCTION.ORDERS.STATUS.REFRIGERATING'
      : status === 'ready_to_pack' ? 'PRODUCTION.ORDERS.STATUS.READY_TO_PACK' : 'PRODUCTION.ORDERS.STATUS.IN_PREPARATION';
  }

  /** Muestra la sección de liberación (en refrigeración o ya lista para empacar). */
  get hasRelease(): boolean {
    return !!this.order?.release;
  }

  /** Primera hora habilitada (ISO) o `null`. */
  get releasableFrom(): string | null {
    return this.order?.release?.releasableFrom ?? null;
  }

  get canRelease(): boolean {
    const from = this.releasableFrom;
    if (this.order?.status !== 'refrigerating' || !from) return false;
    return this.order.release?.canRelease === true || this.now >= Date.parse(from);
  }

  /** Tiempo transcurrido desde el ingreso a refrigeración, «Xh Ymin». */
  get elapsed(): string {
    const entered = this.order?.enteredAt;
    if (!entered) return '—';
    const end = this.order?.status === 'ready_to_pack' && this.order.releasedAt ? Date.parse(this.order.releasedAt) : this.now;
    const minutes = Math.max(0, Math.floor((end - Date.parse(entered)) / 60000));
    return tr('PRODUCTION.ORDERS.RELEASE.HOURS_MIN', { hours: Math.floor(minutes / 60), minutes: minutes % 60 });
  }

  formatDateTime(value: string): string {
    return formatDate(value, 'dd/MM/yyyy HH:mm', 'en-US');
  }

  /** Precio unitario sin ceros de relleno (el servidor envía 6 decimales). */
  readonly unitPrice = formatUnitCost;

  /** Qué hay que habilitar para poder recalcular el costo (texto del tooltip del botón deshabilitado). */
  get recostTooltip(): string {
    switch (this.order?.recostBlocker) {
      case 'costing_disabled': return tr('PRODUCTION.ORDERS.RECOST.BLOCKED.COSTING_DISABLED');
      case 'costing_not_valued': return tr('PRODUCTION.ORDERS.RECOST.BLOCKED.COSTING_NOT_VALUED');
      case 'missing_average': return tr('PRODUCTION.ORDERS.RECOST.BLOCKED.MISSING_AVERAGE');
      default: return tr('PRODUCTION.ORDERS.RECOST.BLOCKED.UNKNOWN');
    }
  }

  recost(): void {
    const order = this.order;
    if (!order || this.recosting || !order.canRecost) return;
    this.recosting = true;
    this.actionError = '';
    this.success = '';
    this.api.recost(order.id).pipe(finalize(() => this.recosting = false), takeUntilDestroyed(this.destroyRef)).subscribe({
      next: updated => {
        this.order = updated;
        const pending = updated.costTotal === null || (updated.packing?.packings ?? []).some(entry => entry.costTotal === null);
        if (pending) this.actionError = tr('PRODUCTION.ORDERS.RECOST.PARTIAL');
        else this.success = tr('PRODUCTION.ORDERS.RECOST.DONE');
      },
      error: (error: OrderApiError) => this.actionError = error.fields.code === 'cost_unavailable'
        ? tr('PRODUCTION.ORDERS.RECOST.UNAVAILABLE') : error.message,
    });
  }

  async release(): Promise<void> {
    const order = this.order;
    if (!order || this.releasing || !this.canRelease) return;
    this.releasing = true;
    this.actionError = '';
    this.success = '';
    const result = await Swal.fire({
      title: tr('PRODUCTION.ORDERS.RELEASE.CONFIRM_TITLE', { lot: order.lot?.code ?? '' }),
      text: tr('PRODUCTION.ORDERS.RELEASE.CONFIRM_TEXT', {
        quantity: formatQuantity(order.actualOutput ?? '0'), unit: order.resultProduct.unit?.abbreviation ?? '' }),
      showCancelButton: true, confirmButtonText: tr('PRODUCTION.ORDERS.RELEASE.ACTION'), cancelButtonText: tr('COMMON.CANCELAR'),
    });
    if (!result.isConfirmed || this.destroyRef.destroyed) { this.releasing = false; return; }
    this.api.release(order.id).pipe(finalize(() => this.releasing = false), takeUntilDestroyed(this.destroyRef)).subscribe({
      next: released => { this.order = released; this.success = tr('PRODUCTION.ORDERS.RELEASE.DONE'); },
      error: (error: OrderApiError) => {
        const from = error.fields.releasableFrom;
        this.actionError = error.fields.code === 'release_too_early' && from
          ? tr('PRODUCTION.ORDERS.RELEASE.TOO_EARLY', { date: this.formatDateTime(from) }) : error.message;
        if (error.fields.code === 'release_too_early') this.load();
      },
    });
  }

  /** Cuñapés a granel ya empacados y packs obtenidos, sumando todas las tandas. */
  get packedBulk(): string {
    const total = (this.order?.packing?.packings ?? []).reduce((sum, entry) => sum + Number(entry.bulkQuantity), 0);
    return formatQuantity(total.toFixed(4));
  }

  get packedPacks(): number {
    return (this.order?.packing?.packings ?? []).reduce((sum, entry) => sum + entry.packs, 0);
  }

  /** A granel: en refrigeración el físico (bloqueado); liberado, lo disponible para empacar. */
  get bulkBalance(): string | null {
    const lot = this.order?.lot;
    if (!lot) return null;
    return this.order?.status === 'ready_to_pack' ? lot.availableQuantity : lot.physicalQuantity;
  }

  /** El pack necesita al menos un pack completo a granel. */
  get canPack(): boolean {
    const packing = this.order?.packing;
    return this.order?.status === 'ready_to_pack' && !!packing && Number(packing.bulkAvailable) >= packing.unitsPerPack;
  }

  openPack(): void {
    const order = this.order;
    if (!order || !this.canPack) return;
    this.actionError = '';
    this.success = '';
    const ref = this.modal.open(PackDialogComponent, { backdrop: 'static' });
    (ref.componentInstance as PackDialogComponent).order = order;
    ref.result.then((updated: ProductionOrder) => {
      this.order = updated;
      this.success = tr('PRODUCTION.ORDERS.PACK.DONE');
    }, () => undefined);
  }

  /** Tono del badge de estado (icono + texto, nunca solo color). */
  get statusTone(): StatusTone {
    const status = this.order?.status;
    return status === 'draft' ? 'muted' : status === 'refrigerating' ? 'info' : status === 'ready_to_pack' ? 'success' : 'warning';
  }

  /** Las cuatro etapas con su fecha y si están hechas, es la actual o faltan. */
  get steps(): OrderStep[] {
    const order = this.order;
    if (!order) return [];
    const current = ['draft', 'in_preparation', 'refrigerating', 'ready_to_pack'].indexOf(order.status);
    const dates = [order.createdAt, order.startedAt, order.enteredAt, order.releasedAt];
    const labels = ['PRODUCTION.ORDERS.STATUS.DRAFT', 'PRODUCTION.ORDERS.STATUS.IN_PREPARATION',
      'PRODUCTION.ORDERS.STATUS.REFRIGERATING', 'PRODUCTION.ORDERS.STATUS.READY_TO_PACK'];
    return labels.map((label, index) => ({
      key: label, label, date: index <= current ? dates[index] : null,
      // «Listo para empacar» es el final del flujo: cuando se alcanza queda como hecho.
      state: index < current || (index === current && order.status === 'ready_to_pack') ? 'done' : index === current ? 'current' : 'pending',
    }));
  }

  /** Avance (0–100) del tiempo en refrigeración hacia el mínimo configurado. */
  get progressPercent(): number {
    const order = this.order;
    if (!order?.release || !order.enteredAt) return 0;
    if (order.status === 'ready_to_pack') return 100;
    const total = order.release.minHours * 60;
    if (total <= 0) return 100;
    const minutes = Math.max(0, (this.now - Date.parse(order.enteredAt)) / 60000);
    return Math.min(100, Math.round((minutes / total) * 100));
  }

  /** Consumo real − previsto con aritmética entera («+0.5 kg» / «−1 kg»); `null` si no hay consumo real o no difiere. */
  difference(line: ProductionOrderIngredient): string | null {
    const expected = toScaled(line.expectedQuantity);
    const actual = line.actualQuantity === null ? null : toScaled(line.actualQuantity);
    if (expected === null || actual === null || actual === expected) return null;
    const delta = actual - expected;
    const text = fromScaled(delta < 0n ? -delta : delta);
    return `${delta < 0n ? '−' : '+'}${text} ${line.unitAbbreviation ?? ''}`.trim();
  }

  async start(): Promise<void> {
    const order = this.order;
    if (!order || this.starting || order.status !== 'draft') return;
    this.starting = true;
    this.actionError = '';
    this.success = '';
    const result = await Swal.fire({
      title: tr('PRODUCTION.ORDERS.CONFIRM_START_TITLE', { number: formatOrderNumber(order.number) }),
      text: tr('PRODUCTION.ORDERS.CONFIRM_START_TEXT'),
      showCancelButton: true, confirmButtonText: tr('PRODUCTION.ORDERS.START'), cancelButtonText: tr('COMMON.CANCELAR'),
    });
    if (!result.isConfirmed || this.destroyRef.destroyed) { this.starting = false; return; }
    this.api.start(order.id).pipe(finalize(() => this.starting = false), takeUntilDestroyed(this.destroyRef)).subscribe({
      next: started => { this.order = started; this.success = tr('PRODUCTION.ORDERS.STARTED'); },
      error: (error: OrderApiError) => this.actionError = error.fields.warehouseId ?? error.message,
    });
  }
}
