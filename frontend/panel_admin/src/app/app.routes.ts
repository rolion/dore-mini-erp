import { Route } from '@angular/router';
import { MainLayoutComponent } from './layout/app-layout/main-layout/main-layout.component';
import { AuthGuard } from './core/guard/auth.guard';
import { AuthLayoutComponent } from './layout/app-layout/auth-layout/auth-layout.component';
import { moduleGuard } from './core/guard/module.guard';
import { unsavedChangesGuard } from './core/guard/unsaved-changes.guard';
import { Page404Component } from './authentication/page404/page404.component';
import { LEGACY_REDIRECTS } from './core/routing/legacy-redirects';
import { clinicalGuard } from './features/dentistry/clinical.guard';
import { personnelAdminGuard } from './features/personnel/personnel.routes';

export const APP_ROUTE: Route[] = [
    // Landing pública (sin AuthGuard ni layout del panel), carga diferida.
    {
        path: '',
        pathMatch: 'full',
        loadComponent: () => import('./features/landing').then((m) => m.LandingComponent),
    },
    {
        path: 'pocketbiz',
        children: [
    // El grupo privado va primero: "/pocketbiz" (vacío) debe resolver a su redirect y no al layout
    // público vacío; "login", "signup", etc. no coinciden con sus hijas y caen al grupo público.
    {
        path: '',
        component: MainLayoutComponent,
        canActivate: [AuthGuard],
        children: [
            { path: '', redirectTo: 'dashboard/main', pathMatch: 'full' },
            {
                path: 'agenda/citas',
                canActivate: [moduleGuard, personnelAdminGuard],
                data: { module: 'agenda' },
                loadComponent: () => import('./features/agenda/pages/appointment-list.component').then(m => m.AppointmentListComponent),
            },
            {
                path: 'agenda/citas/nueva',
                canActivate: [moduleGuard, personnelAdminGuard],
                data: { module: 'agenda' },
                loadComponent: () => import('./features/agenda/pages/appointment-form.component').then(m => m.AppointmentFormComponent),
            },
            {
                path: 'agenda/citas/:id',
                canActivate: [moduleGuard, personnelAdminGuard],
                data: { module: 'agenda' },
                loadComponent: () => import('./features/agenda/pages/appointment-detail.component').then(m => m.AppointmentDetailComponent),
            },
            {
                path: 'agenda/configuracion/horarios',
                canActivate: [moduleGuard, personnelAdminGuard],
                data: { module: 'agenda' },
                loadComponent: () => import('./features/agenda/agenda.component').then(m => m.AgendaComponent),
            },
            {
                path: 'quotations/proformas',
                canActivate: [moduleGuard],
                data: { module: 'quotations' },
                loadComponent: () => import('./features/quotations/pages/proforma-list.component').then(m => m.ProformaListComponent),
            },
            {
                path: 'quotations/proformas/nueva',
                canActivate: [moduleGuard],
                canDeactivate: [unsavedChangesGuard],
                data: { module: 'quotations' },
                loadComponent: () => import('./features/quotations/pages/proforma-form.component').then(m => m.ProformaFormComponent),
            },
            {
                path: 'quotations/proformas/:id/editar',
                canActivate: [moduleGuard],
                canDeactivate: [unsavedChangesGuard],
                data: { module: 'quotations' },
                loadComponent: () => import('./features/quotations/pages/proforma-form.component').then(m => m.ProformaFormComponent),
            },
            {
                path: 'quotations/proformas/:id/imprimir',
                canActivate: [moduleGuard],
                data: { module: 'quotations', base: 'quotations/proformas' },
                loadComponent: () => import('./shared/components/proforma-decisions/proforma-print-page.component').then(m => m.ProformaPrintPageComponent),
            },
            {
                path: 'quotations/proformas/:id',
                canActivate: [moduleGuard],
                data: { module: 'quotations' },
                loadComponent: () => import('./features/quotations/pages/proforma-detail.component').then(m => m.ProformaDetailComponent),
            },
            {
                path: 'receivables',
                canActivate: [moduleGuard],
                data: { module: 'receivables' },
                loadComponent: () => import('./features/receivables/pages/obligation-list.component').then(m => m.ObligationListComponent),
            },
            {
                path: 'receivables/settings',
                canActivate: [moduleGuard],
                canDeactivate: [unsavedChangesGuard],
                data: { module: 'receivables', settingsModule: 'receivables' },
                loadComponent: () =>
                    import('./features/settings/pages/module-settings/module-settings.component').then(
                        (m) => m.ModuleSettingsComponent
                    ),
            },
            {
                path: 'receivables/:kind/:number',
                canActivate: [moduleGuard],
                data: { module: 'receivables' },
                loadComponent: () => import('./features/receivables/pages/commitment-detail.component').then(m => m.CommitmentDetailComponent),
            },
            {
                path: 'dentistry/reports/receivable',
                canActivate: [moduleGuard, clinicalGuard],
                data: { module: 'dentistry', report: 'dental-receivable' },
                loadComponent: () =>
                    import('./shared/components/document-report/document-report.component').then(
                        (m) => m.DocumentReportComponent
                    ),
            },
            {
                path: 'dentistry/reports/paid',
                canActivate: [moduleGuard, clinicalGuard],
                data: { module: 'dentistry', report: 'dental-paid' },
                loadComponent: () =>
                    import('./shared/components/document-report/document-report.component').then(
                        (m) => m.DocumentReportComponent
                    ),
            },
            {
                path: 'dentistry',
                canActivate: [moduleGuard],
                data: { module: 'dentistry' },
                loadChildren: () => import('./features/dentistry/dentistry.routes').then(m => m.DENTISTRY_ROUTES),
            },
            {
                // Sin `moduleGuard`: la empresa configura sus cuentas antes de habilitar Contabilidad (DDR).
                path: 'accounting/settings',
                loadComponent: () => import('./features/accounting/pages/accounting-settings/accounting-settings.component').then(m => m.AccountingSettingsComponent),
            },
            {
                // Métodos de pago, Egresos y Corte: sin submenú propio hasta CONT-12/13; también sin `moduleGuard`.
                path: 'accounting/settings/legacy',
                loadComponent: () => import('./features/accounting/pages/accounting-legacy-settings/accounting-legacy-settings.component').then(m => m.AccountingLegacySettingsComponent),
            },
            {
                // Sin `moduleGuard`: las cuentas se preparan antes de habilitar Contabilidad (DDR).
                path: 'accounting/accounts',
                loadComponent: () => import('./features/accounting/pages/accounts/accounts-page.component').then(m => m.AccountsPageComponent),
            },
            {
                path: 'accounting/journal',
                canActivate: [moduleGuard],
                data: { module: 'accounting' },
                loadComponent: () => import('./features/accounting/pages/journal-list/journal-list.component').then(m => m.JournalListComponent),
            },
            {
                path: 'accounting/journal/new',
                canActivate: [moduleGuard],
                canDeactivate: [unsavedChangesGuard],
                data: { module: 'accounting' },
                loadComponent: () => import('./features/accounting/pages/journal-form/journal-form.component').then(m => m.JournalFormComponent),
            },
            {
                path: 'accounting/journal/:id',
                canActivate: [moduleGuard],
                data: { module: 'accounting' },
                loadComponent: () => import('./features/accounting/pages/journal-detail/journal-detail.component').then(m => m.JournalDetailComponent),
            },
            {
                path: 'accounting/balances',
                canActivate: [moduleGuard],
                data: { module: 'accounting' },
                loadComponent: () => import('./features/accounting/pages/balances/balances-page.component').then(m => m.BalancesPageComponent),
            },
            {
                path: 'accounting/cash-flow',
                canActivate: [moduleGuard],
                data: { module: 'accounting' },
                loadComponent: () => import('./features/accounting/pages/cash-flow/cash-flow.component').then(m => m.CashFlowComponent),
            },
            {
                path: 'accounting/income-expense',
                canActivate: [moduleGuard],
                data: { module: 'accounting' },
                loadComponent: () => import('./features/accounting/pages/income-expense/income-expense.component').then(m => m.IncomeExpenseComponent),
            },
            {
                path: 'accounting/balance-sheet',
                canActivate: [moduleGuard],
                data: { module: 'accounting' },
                loadComponent: () => import('./features/accounting/pages/balance-sheet/balance-sheet.component').then(m => m.BalanceSheetComponent),
            },
            {
                path: 'accounting/entries',
                canActivate: [moduleGuard],
                data: { module: 'accounting' },
                loadComponent: () => import('./features/accounting/pages/entry-list/entry-list.component').then(m => m.EntryListComponent),
            },
            {
                path: 'accounting/regularization',
                canActivate: [moduleGuard],
                data: { module: 'accounting' },
                loadComponent: () => import('./features/accounting/pages/regularization/regularization.component').then(m => m.RegularizationComponent),
            },
            {
                path: 'accounting/entries/:id',
                canActivate: [moduleGuard],
                data: { module: 'accounting' },
                loadComponent: () => import('./features/accounting/pages/entry-detail/entry-detail.component').then(m => m.EntryDetailComponent),
            },
            {
                path: 'personnel',
                canActivate: [moduleGuard],
                data: { module: 'personnel' },
                loadChildren: () => import('./features/personnel/personnel.routes').then(m => m.PERSONNEL_ROUTES),
            },
            {
                path: 'dashboard',
                canActivate: [moduleGuard],
                data: { module: 'reporting' },
                loadChildren: () =>
                    import('./dashboard/dashboard.routes').then((m) => m.DASHBOARD_ROUTE),
            },
            {
                path: 'catalog/products',
                canActivate: [moduleGuard],
                data: { module: 'catalog' },
                loadChildren: () =>
                    import('./features/products/products.routes').then((m) => m.PRODUCTS_ROUTE),
            },
            {
                path: 'catalog/services',
                canActivate: [moduleGuard],
                data: { module: 'services' },
                loadChildren: () =>
                    import('./features/services/services.routes').then((m) => m.SERVICES_ROUTE),
            },
            {
                path: 'customers',
                canActivate: [moduleGuard],
                data: { module: 'customers' },
                loadChildren: () =>
                    import('./features/customers/customers.routes').then((m) => m.CUSTOMERS_ROUTE),
            },
            {
                path: 'crm/customers',
                canActivate: [moduleGuard],
                data: { module: 'customers' },
                loadChildren: () =>
                    import('./features/crm/crm.routes').then((m) => m.CRM_CUSTOMERS_ROUTE),
            },
            {
                path: 'crm/board',
                canActivate: [moduleGuard],
                data: { module: 'customers' },
                loadChildren: () =>
                    import('./features/crm/crm.routes').then((m) => m.CRM_BOARD_ROUTE),
            },
            {
                path: 'crm/opportunities',
                canActivate: [moduleGuard],
                data: { module: 'customers' },
                loadChildren: () =>
                    import('./features/crm/crm.routes').then((m) => m.CRM_OPPORTUNITIES_ROUTE),
            },
            {
                path: 'crm/leads',
                canActivate: [moduleGuard],
                data: { module: 'customers' },
                loadChildren: () =>
                    import('./features/crm/crm.routes').then((m) => m.CRM_LEADS_ROUTE),
            },
            {
                path: 'crm/tasks',
                canActivate: [moduleGuard],
                data: { module: 'customers' },
                loadChildren: () =>
                    import('./features/crm/crm.routes').then((m) => m.CRM_TASKS_ROUTE),
            },
            {
                path: 'crm/inbox',
                canActivate: [moduleGuard],
                data: { module: 'customers' },
                loadChildren: () =>
                    import('./features/crm/crm.routes').then((m) => m.CRM_INBOX_ROUTE),
            },
            {
                path: 'sales/orders',
                canActivate: [moduleGuard],
                data: { module: 'sales' },
                loadChildren: () =>
                    import('./features/sales/sales.routes').then((m) => m.SALES_ORDERS_ROUTE),
            },
            {
                path: 'sales/reports/income',
                canActivate: [moduleGuard],
                data: { module: 'sales', report: 'paid' },
                loadComponent: () =>
                    import('./shared/components/document-report/document-report.component').then(
                        (m) => m.DocumentReportComponent
                    ),
            },
            {
                path: 'sales/reports/receivable',
                canActivate: [moduleGuard],
                data: { module: 'sales', report: 'receivable' },
                loadComponent: () =>
                    import('./shared/components/document-report/document-report.component').then(
                        (m) => m.DocumentReportComponent
                    ),
            },
            {
                // Importar ventas (asistente e historial): bajo Ventas; el servidor exige rol admin.
                path: 'sales/import',
                canActivate: [moduleGuard],
                data: { module: 'sales' },
                loadChildren: () =>
                    import('./features/data-import/data-import.routes').then((m) => m.DATA_IMPORT_ROUTE),
            },
            {
                path: 'sales/settings',
                canActivate: [moduleGuard],
                canDeactivate: [unsavedChangesGuard],
                data: { module: 'sales', settingsModule: 'sales' },
                loadComponent: () =>
                    import('./features/settings/pages/module-settings/module-settings.component').then(
                        (m) => m.ModuleSettingsComponent
                    ),
            },
            {
                path: 'expenses',
                canActivate: [moduleGuard],
                data: { module: 'expenses' },
                loadChildren: () =>
                    import('./features/expenses/expenses.routes').then((m) => m.EXPENSES_ROUTE),
            },
            {
                path: 'reports',
                canActivate: [moduleGuard],
                data: { module: 'reporting' },
                loadChildren: () =>
                    import('./features/reporting/reporting.routes').then((m) => m.REPORTS_ROUTE),
            },
            {
                path: 'inventory',
                canActivate: [moduleGuard],
                data: { module: 'inventory', title: 'Inventario' },
                loadComponent: () =>
                    import('./features/settings/pages/coming-soon/coming-soon.component').then(
                        (m) => m.ComingSoonComponent
                    ),
            },
            {
                path: 'purchases/reports/paid',
                canActivate: [moduleGuard],
                data: { module: 'purchases', report: 'purchases-paid' },
                loadComponent: () =>
                    import('./shared/components/document-report/document-report.component').then(
                        (m) => m.DocumentReportComponent
                    ),
            },
            {
                path: 'purchases/reports/payable',
                canActivate: [moduleGuard],
                data: { module: 'purchases', report: 'purchases-payable' },
                loadComponent: () =>
                    import('./shared/components/document-report/document-report.component').then(
                        (m) => m.DocumentReportComponent
                    ),
            },
            {
                path: 'purchases/suppliers',
                canActivate: [moduleGuard],
                data: { module: 'purchases' },
                loadChildren: () =>
                    import('./features/purchases/purchases.routes').then((m) => m.SUPPLIERS_ROUTE),
            },
            {
                path: 'purchases/settings',
                canActivate: [moduleGuard],
                canDeactivate: [unsavedChangesGuard],
                data: { module: 'purchases', settingsModule: 'purchases' },
                loadComponent: () =>
                    import('./features/settings/pages/module-settings/module-settings.component').then(
                        (m) => m.ModuleSettingsComponent
                    ),
            },
            {
                path: 'purchases',
                canActivate: [moduleGuard],
                data: { module: 'purchases' },
                loadChildren: () =>
                    import('./features/purchases/purchases.routes').then((m) => m.PURCHASES_ROUTE),
            },
            {
                path: 'inventory/stock',
                canActivate: [moduleGuard],
                data: { module: 'inventory' },
                loadComponent: () =>
                    import('./features/inventory/pages/stock-list/stock-list.component').then(
                        (m) => m.StockListComponent
                    ),
            },
            {
                path: 'inventory/stock/:productId/:warehouseId',
                canActivate: [moduleGuard],
                data: { module: 'inventory' },
                loadComponent: () =>
                    import('./features/inventory/pages/stock-detail/stock-detail.component').then(
                        (m) => m.StockDetailComponent
                    ),
            },
            {
                path: 'inventory/stock/opening',
                canActivate: [moduleGuard],
                canDeactivate: [unsavedChangesGuard],
                data: { module: 'inventory' },
                loadComponent: () =>
                    import('./features/inventory/pages/stock-opening/stock-opening.component').then(
                        (m) => m.StockOpeningComponent
                    ),
            },
            {
                path: 'inventory/valuation',
                canActivate: [moduleGuard],
                canDeactivate: [unsavedChangesGuard],
                data: { module: 'costing' },
                loadComponent: () =>
                    import('./features/inventory/pages/valuation/valuation.component').then(
                        (m) => m.ValuationComponent
                    ),
            },
            {
                path: 'inventory/configuration',
                canActivate: [moduleGuard],
                data: { module: 'inventory' },
                loadComponent: () =>
                    import('./features/inventory/pages/inventory-configuration/inventory-configuration.component').then(
                        (m) => m.InventoryConfigurationComponent
                    ),
            },
            {
                path: 'inventory/movements',
                canActivate: [moduleGuard],
                data: { module: 'inventory' },
                loadChildren: () =>
                    import('./features/inventory/inventory.routes').then((m) => m.INVENTORY_MOVEMENTS_ROUTE),
            },
            {
                path: 'inventory/adjustments',
                canActivate: [moduleGuard],
                data: { module: 'inventory' },
                loadComponent: () =>
                    import('./features/inventory/pages/adjustment-list/adjustment-list.component').then(
                        (m) => m.AdjustmentListComponent
                    ),
            },
            {
                path: 'inventory/adjustments/new',
                canActivate: [moduleGuard],
                canDeactivate: [unsavedChangesGuard],
                data: { module: 'inventory' },
                loadComponent: () =>
                    import('./features/inventory/pages/adjustment-form/adjustment-form.component').then(
                        (m) => m.AdjustmentFormComponent
                    ),
            },
            {
                path: 'inventory/adjustments/:id',
                canActivate: [moduleGuard],
                data: { module: 'inventory' },
                loadComponent: () =>
                    import('./features/inventory/pages/adjustment-detail/adjustment-detail.component').then(
                        (m) => m.AdjustmentDetailComponent
                    ),
            },
            {
                path: 'inventory/settings',
                canActivate: [moduleGuard],
                canDeactivate: [unsavedChangesGuard],
                data: { module: 'inventory', settingsModule: 'inventory' },
                loadComponent: () =>
                    import('./features/settings/pages/module-settings/module-settings.component').then(
                        (m) => m.ModuleSettingsComponent
                    ),
            },
            {
                path: 'module-disabled',
                loadComponent: () =>
                    import('./features/settings/pages/module-disabled/module-disabled.component').then(
                        (m) => m.ModuleDisabledComponent
                    ),
            },
            {
                path: 'settings/integrations/whatsapp',
                loadComponent: () =>
                    import('./features/settings/pages/whatsapp-integration/whatsapp-integration.component').then(
                        (m) => m.WhatsappIntegrationComponent
                    ),
            },
            {
                path: 'settings/modules',
                loadComponent: () =>
                    import('./features/settings/pages/module-list/module-list.component').then(
                        (m) => m.ModuleListComponent
                    ),
            },
            {
                path: 'advance-table',
                loadChildren: () =>
                    import('./advance-table/advance-table.routes').then(
                        (m) => m.ADVANCE_TABLE_ROUTE
                    ),
            },
            {
                path: 'advanced',
                loadChildren: () =>
                    import('./advanced-component/advanced-component.routes').then(
                        (m) => m.ADVANCE_COMPONENT_ROUTE
                    ),
            },
            {
                path: 'calendar',
                loadChildren: () =>
                    import('./calendar/calendar.routes').then((m) => m.CALENDAR_ROUTE),
            },
            {
                path: 'email',
                loadChildren: () =>
                    import('./email/email.routes').then((m) => m.EMAIL_ROUTE),
            },
            {
                path: 'apps',
                loadChildren: () =>
                    import('./apps/apps.routes').then((m) => m.APPS_ROUTE),
            },
            {
                path: 'widget',
                loadChildren: () =>
                    import('./widget/widget.routes').then((m) => m.WIDGET_ROUTE),
            },
            {
                path: 'ui',
                loadChildren: () => import('./ui/ui.routes').then((m) => m.UI_ROUTE),
            },
            {
                path: 'forms',
                loadChildren: () =>
                    import('./forms/forms.routes').then((m) => m.FORMS_ROUTE),
            },

            {
                path: 'charts',
                loadChildren: () =>
                    import('./charts/charts.routes').then((m) => m.CHART_ROUTE),
            },
            {
                path: 'icons',
                loadChildren: () =>
                    import('./icons/icons.routes').then((m) => m.ICONS_ROUTE),
            },
            {
                path: 'extra-pages',
                loadChildren: () =>
                    import('./extra-pages/extra-pages.routes').then(
                        (m) => m.EXTRA_PAGES_ROUTE
                    ),
            },
            {
                path: 'maps',
                loadChildren: () =>
                    import('./maps/maps.routes').then((m) => m.MAPS_ROUTE),
            },
            {
                path: 'multilevel',
                loadChildren: () =>
                    import('./multilevel/multilevel.routes').then(
                        (m) => m.MULTILEVEL_ROUTE
                    ),
            },
            {
                path: 'tables',
                loadChildren: () =>
                    import('./tables/tables.routes').then((m) => m.TABLES_ROUTE),
            },
            {
                path: 'data-tables',
                loadChildren: () =>
                    import('./data-tables/data-tables.routes').then(
                        (m) => m.DATATABLE_ROUTE
                    ),
            },
        ],
    },
    {
        path: '',
        component: AuthLayoutComponent,
        loadChildren: () =>
            import('./authentication/auth.routes').then((m) => m.AUTH_ROUTE),
    },
        ],
    },
    // Compatibilidad temporal con las URLs anteriores a /pocketbiz (ver ADR).
    ...LEGACY_REDIRECTS,
    { path: '**', component: Page404Component },
];
