# ADR-precargar-servicios-desde-hallazgos-catalogo-de-diagnosticos: Catálogo de diagnósticos por empresa como primera fuente del servicio sugerido

**Estado:** Propuesto (decisión 4 reemplazada en v4 por `ADR-precargar-servicios-desde-hallazgos-diagnostico-unica-fuente`: sin respaldo por condición ni alternativas)
**Task relacionado:** TASK-precargar-servicios-desde-hallazgos
**Fecha:** 2026-12-03

## Contexto
El ADR `servicio-por-condicion-y-sugerencias` resolvió la precarga del plan con un servicio por condición. El usuario amplía (2026-12-03): un catálogo de diagnósticos por pieza + condición + superficies con servicio opcional, que alimenta el campo «Diagnóstico» del hallazgo y que, según su decisión, es la **primera** fuente del servicio sugerido en el plan («Diagnóstico primero»; la condición queda como respaldo). Se carga a mano o importando un CSV (ejemplo del usuario: 580 filas de dentición permanente, servicios como texto).

## Decisión
1. **Tabla `dentistry_diagnosis`** por empresa: `piece` (FDI válido), `condition` (código del catálogo del odontograma), `surfaces` (códigos ordenados, vacío para pieza completa), `diagnosis` (≤ 500, el mismo límite del hallazgo), `diagnosis_key` (texto normalizado: recortado, espacios simples, minúsculas), `service_id` opcional (UUID del catálogo, sin FK entre módulos), auditoría (`created_by`, `created_at`, `updated_at`). Única por `(company_id, piece, condition, surfaces, diagnosis_key)`; índice por `(company_id, piece)`.
2. **Dominio puro** `domain/diagnoses.py`: normalización, validación (pieza válida, condición existente, superficies válidas para la pieza y coherentes con el alcance de la condición, servicio activo si viene) y lectura de las filas del CSV (`parse_rows`), que traduce «Hallazgo» por abreviatura (`CAR · Caries` → `caries`), «Superficie» por los códigos antes de « · » unidos por «+» («Toda la pieza», «No aplica», «No registrada» → sin superficies; «V · Vestibular, zona cervical» → `V`), «—» como sin servicio, y devuelve filas válidas + omitidas con motivo (p. ej. «S/E · Sin evaluar» no existe en el catálogo).
3. **Sin vínculo por id con el hallazgo.** El hallazgo sigue guardando su texto de diagnóstico; la correspondencia se hace por clave `(pieza, condición, superficies, diagnosis_key)` en el momento de sugerir. Borrar o editar una entrada no toca evaluaciones confirmadas (inmutables) ni planes.
4. **Sugerencia del plan**: `suggest`/`compute_sync` reciben un mapa `clave de diagnóstico → servicio`. Para cada hallazgo: si su diagnóstico está en el catálogo con servicio activo, se sugiere ese servicio (aun para condiciones de estado como `missing`, porque el diagnóstico lo indica); si no, rige la regla por condición vigente (que excluye `healthy`/`missing`). Las alternativas siguen saliendo de la regla de la condición (más su predeterminado si difiere). `adjusted` compara con ese mismo servicio resuelto. `finding_key` no cambia.
5. **Importación síncrona** `POST diagnoses/import/` (multipart, `.csv` UTF-8 con o sin BOM, ≤ 1 MB, ≤ 5000 filas, columnas por nombre de encabezado): crea solo claves nuevas (idempotente), enlaza servicios por nombre exacto sin distinguir mayúsculas entre los **activos** de la empresa y deja sin servicio los no encontrados, informando cada caso. Lectura de CSV propia de `dentistry` con la librería estándar (no se importa infraestructura de `data_import`).
6. **Búsqueda de servicios por nombre** como función nueva de la fachada `service_catalog.services` (`active_services_by_names`), usada por el adaptador `ServiceLookup`; respeta la regla de módulos (solo fachada).
7. **API** bajo `/api/dentistry/diagnoses/` (lista filtrable y paginada, alta, edición, borrado, importación) con `CompanyClinicalPermission` y `REQUIRED_MODULES`. El odontograma pide las entradas de la pieza seleccionada (`?piece=`) y filtra en el cliente por condición y superficies.
8. **Migración `0010_diagnoses`** aditiva; `0009` no se edita.
9. **(v3) Creación desde la importación.** Escrituras entre módulos solo por fachadas públicas nuevas: `service_catalog.services.create_service(company_id, name, base_price, duration_minutes, specialty_id)` (pasa por el caso de uso `ServiceCatalog.create`, con su validación y la de especialidad) y `personnel.services.ensure_specialties(company_id, names, actor_id)` (devuelve las activas por nombre y crea las faltantes con el agregado `Specialty`; vacío si Personal no está habilitado). `services_by_names(..., include_inactive=True)` evita duplicar un servicio inactivo. Nueva dependencia de escritura `dentistry → personnel` (ya existía la de lectura). Todo corre dentro de la transacción de la importación: si algo falla no queda nada a medias. Sin migraciones.

## Alternativas consideradas
- **FK del hallazgo a la entrada del catálogo**: exige migrar hallazgos y rompe con borrados/ediciones; el texto ya es el dato clínico. Descartada.
- **Reemplazar la configuración por condición**: el usuario eligió mantenerla como respaldo. Descartada.
- **Reutilizar `data_import`** (cola asíncrona, perfiles de ventas): acoplamiento y complejidad sin necesidad para ≤ 5000 filas. Descartada.
- **Crear servicios faltantes al importar**: el usuario eligió dejarlos sin servicio. Descartada.

## Estrategia de rollback / mitigación
Tabla nueva y aditiva: revertir el código deja la tabla sin uso; `migrate dentistry 0009` la elimina sin tocar otros datos. La sugerencia del plan conserva el respaldo por condición, así que vaciar el catálogo vuelve al comportamiento del ADR anterior.

## Consecuencias
- Un diagnóstico con texto distinto (aunque similar) no coincide: la normalización solo ignora mayúsculas y espacios.
- Al editar el texto de una entrada, los hallazgos ya guardados con el texto anterior dejan de coincidir para sugerencias futuras (se sugiere por condición).
- El catálogo clínico sigue provisional; las filas del CSV con condiciones inexistentes se omiten con motivo.
