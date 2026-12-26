# ROADMAP — continuidad y dependencias

Corte: 2026-12-26. Base auditada: `9c5a86d4ad4499f8efdeaa5bc7db245687d75b29`. Revalidar Git antes de actuar.

| Bloque | Estado | Dependencia / siguiente acción |
|---|---|---|
| DATEX II / EMERG-DGT-11 | Integrado; evidencia histórica | Preservar filtros, agrupación y entrega |
| APRS-PROP / PR #224 | Fusionado | No confundir release con producción |
| Permisos Emergencias / PR #225 | Fusionado | Verificar despliegue sólo con autorización |
| GOV-00 | Auditoría remota con reservas | Evidencia en TRAZABILIDAD |
| GOV-01A/B | Documentación propuesta en rama independiente | Pendiente de aceptación |
| GOV-01C | Parcial | Referencias comprobadas contra árbol Git; regresión aislada y Compose pendientes |
| GOV-01D | PR Draft autorizado | Revisar diff remoto y completar gates; sin merge |
| PR #220 Farmacias | Draft pendiente | Revisar base actual y regresión aislada; difusión diaria sigue en main |
| PR #216 TRACE/SNR | Draft aplazado | Preservar rama; no confundir SNR local con traza activa |
| Issue #116 | Abierto en auditoría | Contrastar requisitos con Mobile API |

## Bloqueos de línea base

| ID | Hallazgo | Resolución separada |
|---|---|---|
| GOV-B01 | Falta gobernanza versionada en main | GOV-01 |
| GOV-B02 | Workflow histórico ControlPanel fallido y con escritura | Diagnóstico CI autorizado |
| GOV-B03 | Workflow APRS fallido; causa no confirmada | Diagnóstico CI autorizado |
| GOV-B04 | PR Farmacias pendiente | Revisión independiente |
| GOV-B05 | main sin protección habilitada | Decisión de administración GitHub |
| GOV-B06 | Release anterior al HEAD | Reconciliar versiones sin publicar |
| GOV-B07 | Referencias SDK y Mobile API desactualizadas | Revisión documental específica |
| GOV-B08 | Compatibilidad externa no certificada | Matriz y pruebas de contratos |
| GOV-B09 | TRACE/SNR desfasado | Mantener aplazado |
| GOV-B10 | Estado local/productivo desconocido | Inventario autorizado de solo lectura |

No cerrar bloqueos por mera documentación. Tras GOV-01D, el propietario decide el orden de reparación CI y PR funcionales. No hay autorización implícita de merge o rollout.
