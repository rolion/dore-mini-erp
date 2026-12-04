# REV-2026-12-04-adjuntar-radiografias-documentos-clinicos-07: La vista de listado consulta el repositorio directamente

**Status:** Resolved — nuevo caso de uso `ClinicalDocumentService.list_documents(...)` (valida el paciente y filtra); la vista lo usa.
**Severity:** Low
**Category:** IMPLEMENTATION
**Related plan:** docs/plans/PLAN-2026-12-04-adjuntar-radiografias-documentos-clinicos.md (v2)
**Spec reference:** API-02; docs/architecture/ddd.md
**Plan mode:** COMPLETO
**Suggested owner:** delivery-build

## Description
`PatientDocumentListCreateView.get` llamaba a `service.repository.for_patient(...)`.

## Expected behavior
La vista delega en un caso de uso del servicio.

## Actual behavior
La vista llegaba a infraestructura a través del servicio.

## Evidence
Quality Gate 2 (HEAD `a799972e`): verificaciones automáticas OK (backend 2767 tests, frontend 2076/2076, lint, i18n, build, bandit, `npm audit --omit=dev` 0). Hallazgo por revisión del diff; ningún spec cubría el caso.
