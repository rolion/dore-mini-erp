import { TranslatePipe } from '@ngx-translate/core';
import { Component, inject } from '@angular/core';
import { Route, Router, RouterLink } from '@angular/router';
import { unsavedChangesGuard } from '../../core/guard/unsaved-changes.guard';
import { clinicalGuard } from './clinical.guard';
import { PatientListComponent } from './pages/patient-list.component';
import { PatientDetailComponent } from './pages/patient-detail.component';
import { OdontogramComponent } from './pages/odontogram.component';
import { DentalProformaDetailComponent } from './pages/dental-proforma-detail.component';
import { DentalProformaFormComponent } from './pages/dental-proforma-form.component';
import { EncounterListComponent } from './pages/encounter-list.component';
import { EncounterDetailComponent } from './pages/encounter-detail.component';
import { TreatmentPlanListComponent } from './pages/treatment-plan-list.component';
import { TreatmentPlanFormComponent } from './pages/treatment-plan-form.component';
import { TreatmentPlanDetailComponent } from './pages/treatment-plan-detail.component';
import { DiagnosisListComponent } from './pages/diagnosis-list.component';
import { PatientDocumentsComponent } from './pages/patient-documents.component';
import { ClinicalDocumentDetailComponent } from './pages/clinical-document-detail.component';

@Component({
  selector: 'app-clinical-denied',
  imports: [TranslatePipe, RouterLink],
  template: `<section class="main-content"><div class="card"><div class="card-body">
    <h4>{{ 'DENTISTRY.ROUTES.CLINICAL_ACCESS_UNAVAILABLE' | translate }}</h4><p>{{ 'DENTISTRY.ROUTES.PERMISSION_CHECK_FAILED' | translate }}</p>
    <a class="btn btn-primary" routerLink="/pocketbiz/dentistry/patients">{{ 'COMMON.REINTENTAR' | translate }}</a>
    <a class="btn btn-light ms-2" routerLink="/pocketbiz/dashboard/main">{{ 'COMMON.BACK_TO_HOME' | translate }}</a>
    </div></div></section>`,
})
export class ClinicalDeniedComponent {}

export const DENTISTRY_ROUTES: Route[] = [
  { path: 'access-denied', component: ClinicalDeniedComponent },
  { path: 'appointments', component: EncounterListComponent, canActivate: [clinicalGuard] },
  { path: 'appointments/:appointmentId', component: EncounterDetailComponent, canActivate: [clinicalGuard] },
  { path: 'patients', component: PatientListComponent, canActivate: [clinicalGuard] },
  { path: 'patients/new', pathMatch: 'full', redirectTo: () => inject(Router).createUrlTree(['/pocketbiz/dentistry/patients'], { queryParams: { new: 'true' } }) },
  { path: 'patients/:id', component: PatientDetailComponent, canActivate: [clinicalGuard], canDeactivate: [unsavedChangesGuard] },
  { path: 'patients/:id/documents', component: PatientDocumentsComponent, canActivate: [clinicalGuard] },
  { path: 'documents/:documentId', component: ClinicalDocumentDetailComponent, canActivate: [clinicalGuard] },
  { path: 'patients/:id/odontogram', component: OdontogramComponent, canActivate: [clinicalGuard], canDeactivate: [unsavedChangesGuard] },
  { path: 'patients/:patientId/proformas/nueva', component: DentalProformaFormComponent, canActivate: [clinicalGuard], canDeactivate: [unsavedChangesGuard] },
  { path: 'proformas/:proformaId', component: DentalProformaDetailComponent, canActivate: [clinicalGuard] },
  {
    path: 'proformas/:proformaId/imprimir', canActivate: [clinicalGuard], data: { base: 'dentistry/proformas' },
    loadComponent: () => import('../../shared/components/proforma-decisions/proforma-print-page.component').then(m => m.ProformaPrintPageComponent),
  },
  { path: 'proformas/:proformaId/editar', component: DentalProformaFormComponent, canActivate: [clinicalGuard], canDeactivate: [unsavedChangesGuard] },
  { path: 'treatment-plans', component: TreatmentPlanListComponent, canActivate: [clinicalGuard] },
  { path: 'treatment-plans/nuevo', component: TreatmentPlanFormComponent, canActivate: [clinicalGuard], canDeactivate: [unsavedChangesGuard] },
  { path: 'treatment-plans/:planId', component: TreatmentPlanDetailComponent, canActivate: [clinicalGuard] },
  { path: 'treatment-plans/:planId/editar', component: TreatmentPlanFormComponent, canActivate: [clinicalGuard], canDeactivate: [unsavedChangesGuard] },
  { path: 'diagnoses', component: DiagnosisListComponent, canActivate: [clinicalGuard] },
  { path: '', redirectTo: 'patients', pathMatch: 'full' },
];
