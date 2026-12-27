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
| MC-ADVERT-01/03 | Desarrollo y pruebas dirigidas completados en copia aislada; pendiente revisión del Draft | Validación Linux, revisión de seguridad y aceptación antes de merge / rollout |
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
