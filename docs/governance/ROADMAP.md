# ROADMAP — continuidad y dependencias

Corte: 2026-12-26. HEAD de cierre GOV-01: `e2005b0c77132728b06f555fb14592cbaa6a46a8`. Base histórica auditada: `9c5a86d4ad4499f8efdeaa5bc7db245687d75b29`. Revalidar Git antes de actuar.

| Bloque | Estado | Dependencia / siguiente acción |
|---|---|---|
| DATEX II / EMERG-DGT-11 | Integrado; evidencia histórica | Preservar filtros, agrupación y entrega |
| APRS-PROP / PR #224 | Fusionado | No confundir release con producción |
| Permisos Emergencias / PR #225 | Fusionado | Verificar despliegue sólo con autorización |
| GOV-00 | Auditoría remota con reservas | Evidencia en TRAZABILIDAD |
| GOV-01A/B | Completado | Documentación incorporada en main |
| GOV-01C | PASS documental; excepción autorizada | Regresión Python y Compose NOT RUN; sin aceptación funcional |
| GOV-01D | Completado | PR #226 fusionado; sincronización local GOV-01D-FIX01 PASS |
| GOV-02 | Vigente | Aplicar reglas permanentes |
| GOV-02A | Registro de cierre documental | Consolidación de evidencias; sin runtime |
| CI-01A | Propuesto | Diagnóstico ControlPanel; pendiente de autorización del orden técnico |
| PR #220 Farmacias | Draft pendiente | Revisar base actual y regresión aislada; difusión diaria sigue en main |
| PR #216 TRACE/SNR | Draft aplazado | Preservar rama; no confundir SNR local con traza activa |
| Issue #116 | Abierto en auditoría | Contrastar requisitos con Mobile API |

## Bloqueos de línea base

| ID | Hallazgo | Resolución separada |
|---|---|---|
| GOV-B01 | RESUELTO: gobernanza versionada en main | PR #226 |
| GOV-B02 | Workflow histórico ControlPanel fallido y con escritura | Diagnóstico CI autorizado |
| GOV-B03 | Workflow APRS fallido; causa no confirmada | Diagnóstico CI autorizado |
| GOV-B04 | PR Farmacias pendiente | Revisión independiente |
| GOV-B05 | main sin protección habilitada | Decisión de administración GitHub |
| GOV-B06 | Release anterior al HEAD | Reconciliar versiones sin publicar |
| GOV-B07 | Referencias SDK y Mobile API desactualizadas | Revisión documental específica |
| GOV-B08 | Compatibilidad externa no certificada | Matriz y pruebas de contratos |
| GOV-B09 | TRACE/SNR desfasado | Mantener aplazado |
| GOV-B10 | Git local sincronizado según evidencia aportada; producción no verificada | Inventario autorizado de solo lectura |

No cerrar bloqueos por mera documentación. Tras GOV-01D, el propietario decide el orden de reparación CI y PR funcionales. No hay autorización implícita de merge o rollout.

## Continuidad FARMA — 2026-12-27

| Bloque | Estado | Dependencia |
|---|---|---|
| FARMA-01 | Auditoria completada | Incidencia identificada |
| FARMA-02A-J | Desarrollo validado | Regresion inicial 144/144 |
| FARMA-02K | Correcciones validadas | Regresion final 149/149 |
| FARMA-03A | Documentacion preparada | Evidencias registradas |
| FARMA-03B | Consolidacion local | Verificar commit real |
| FARMA-03C | Pendiente | Revision PR y autorizacion |
| FARMA-04 | Bloqueado | Aceptacion y despliegue autorizados |

Los PR #220 y #216 permanecen independientes.
No se cierran bloqueos historicos de gobernanza
mediante esta actuacion.

## FARMA-03D-FIX03 — 2026-12-27

Validacion local Compose completada: 3/3 PASS.

| Bloque | Estado |
|---|---|
| FARMA-03D | PASS: validacion local |
| FARMA-03E | Pendiente: revision y PR Draft |
| FARMA-03F | Pendiente: fusion autorizada |
| FARMA-04A | Pendiente: validacion GHCR |
| FARMA-04B | Pendiente: actualizacion operativa |

Los PR #220 y #216 permanecen independientes.
