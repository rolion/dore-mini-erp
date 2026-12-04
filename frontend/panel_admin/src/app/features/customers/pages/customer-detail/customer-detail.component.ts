import { tr } from '../../../../core/i18n/translate';
import { TranslatePipe } from '@ngx-translate/core';
import { DatePipe } from '@angular/common';
import { Component, DestroyRef, OnInit, inject } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { ToastrService } from 'ngx-toastr';
import Swal from 'sweetalert2';
import { ModulesService } from '../../../../core/service/modules.service';
import { MoneyPipe } from '../../../../shared/pipes/money.pipe';
import { ReportCardComponent } from '../../../reporting/components/report-card/report-card.component';
import { CustomerPurchaseHistoryComponent } from '../../components/customer-purchase-history/customer-purchase-history.component';
import { Customer, CustomerApiError, CustomerOrderSummary } from '../../models/customer';
import { CustomerPurchaseSummary, summarizePurchases, whatsappUrl } from '../../models/customer-purchase-summary';
import { CustomerOrdersApiService } from '../../services/customer-orders-api.service';
import { CustomersApiService } from '../../services/customers-api.service';

@Component({
  selector: 'app-customer-detail',
  templateUrl: './customer-detail.component.html',
  styleUrl: './customer-detail.component.scss',
  imports: [TranslatePipe, RouterLink, DatePipe, MoneyPipe, ReportCardComponent, CustomerPurchaseHistoryComponent],
})
export class CustomerDetailComponent implements OnInit {
  customer: Customer | null = null;
  loading = true;
  /** Pedidos del cliente, cargados desde Sales (ADR historial-compras) una vez conocido el cliente. */
  orders: CustomerOrderSummary[] = [];
  ordersTotal = 0;
  ordersLoading = false;
  /** Un fallo del historial no impide ver los datos del cliente. */
  ordersError = '';
  /** Cifras del perfil; `null` mientras carga o si el historial falló (no se muestran ceros falsos). */
  summary: CustomerPurchaseSummary | null = null;

  private api = inject(CustomersApiService);
  private modules = inject(ModulesService);
  private ordersApi = inject(CustomerOrdersApiService);
  private route = inject(ActivatedRoute);
  private router = inject(Router);
  private toastr = inject(ToastrService);
  private destroyRef = inject(DestroyRef);

  ngOnInit(): void {
    const id = this.route.snapshot.paramMap.get('id') ?? '';
    this.api
      .get(id)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (customer) => {
          this.customer = customer;
          this.loading = false;
          // Sin el módulo Ventas, su API responde 403 y el interceptor redirige a «Módulo no habilitado».
          if (this.ordersEnabled) {
            this.loadOrders(customer.id);
          }
        },
        error: (err: CustomerApiError) => {
          this.loading = false;
          this.toastr.error(err.message);
          this.router.navigate(['/pocketbiz/customers']);
        },
      });
  }

  /** Con el módulo Pedidos deshabilitado se ocultan las acciones y enlaces a pedidos. */
  get ordersEnabled(): boolean {
    return !this.modules.isDisabled('sales');
  }

  /** Solo un cliente activo puede recibir pedidos nuevos (el selector del pedido lista solo activos). */
  get canCreateOrder(): boolean {
    return !!this.customer?.active && this.ordersEnabled;
  }

  /** El historial parcial hace que las cifras cubran solo los pedidos cargados. */
  get summaryIsPartial(): boolean {
    return this.ordersTotal > this.orders.length;
  }

  whatsappLink(customer: Customer): string | null {
    return whatsappUrl(customer.phone);
  }

  private loadOrders(customerId: string): void {
    this.ordersLoading = true;
    this.ordersError = '';
    this.summary = null;
    this.ordersApi
      .list(customerId)
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe({
        next: (history) => {
          this.orders = history.orders;
          this.ordersTotal = history.total;
          this.summary = summarizePurchases(history.orders);
          this.ordersLoading = false;
        },
        error: (err: Error) => {
          this.ordersError = err.message;
          this.ordersLoading = false;
        },
      });
  }

  async toggleActive(): Promise<void> {
    const customer = this.customer;
    if (!customer || !(await this.confirmToggle(customer))) {
      return;
    }
    const request = customer.active ? this.api.deactivate(customer.id) : this.api.activate(customer.id);
    request.pipe(takeUntilDestroyed(this.destroyRef)).subscribe({
      next: (updated) => {
        this.customer = updated;
        this.toastr.success(updated.active ? tr('CUSTOMERS.CUSTOMER_DETAIL.CLIENTE_ACTIVADO') : tr('CUSTOMERS.CUSTOMER_DETAIL.CLIENTE_DESACTIVADO'));
      },
      error: (err: CustomerApiError) => this.toastr.error(err.message),
    });
  }

  /** Confirmación previa a cambiar el estado; separada para poder sustituirla en pruebas. */
  protected async confirmToggle(customer: Customer): Promise<boolean> {
    const verb = customer.active ? tr('COMMON.VERB_DEACTIVATE') : tr('COMMON.VERB_ACTIVATE');
    const result = await Swal.fire({
      titleText: tr('CUSTOMERS.CUSTOMER_DETAIL.QUIERES_A', { p0: verb, p1: customer.name }),
      text: customer.active
        ? tr('CUSTOMERS.CUSTOMER_DETAIL.DEJARA_DE_APARECER_ENTRE_LOS')
        : tr('CUSTOMERS.CUSTOMER_DETAIL.VOLVERA_A_APARECER_ENTRE_LOS'),
      showCancelButton: true,
      confirmButtonColor: '#8963ff',
      cancelButtonColor: '#fb7823',
      confirmButtonText: tr('CUSTOMERS.CUSTOMER_DETAIL.SI'),
      cancelButtonText: tr('CUSTOMERS.CUSTOMER_QUICK_CREATE.CANCELAR'),
    });
    return result.isConfirmed;
  }
}
