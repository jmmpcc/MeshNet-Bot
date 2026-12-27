# Hoja de ruta técnica — registro de evolución

Este registro complementa, sin sustituir ni reescribir, [Historial_Versiones.md](Historial_Versiones.md), changelogs y documentos específicos de fase. El estado de continuidad se mantiene en [ROADMAP](governance/ROADMAP.md); las evidencias en [TRAZABILIDAD](governance/TRAZABILIDAD.md).

## 2026-12-26 — línea base GOV-00

- Base remota auditada: `9c5a86d4ad4499f8efdeaa5bc7db245687d75b29` (main, PR #225, permisos Emergencias).
- Release v7.0.60: anterior al PR #225; no acredita el despliegue actual.
- DATEX II y APRS-PROP integrados; consultar [EMERG_DGT_06.md](EMERG_DGT_06.md) y PR #224/#225 para evidencias específicas.
- PR #220 Farmacias y #216 TRACE/SNR permanecen independientes, pendientes. Issue #116 requiere contraste con Mobile API.
- GOV-01A/B: propuesta documental para rama feature/governance-01; aceptación pendiente. Sin cambios de runtime. Reversión: descartar la rama antes de fusionar o revertir exclusivamente el cambio documental tras autorización.
- Siguiente bloque: completar GOV-01C y revisar el PR Draft autorizado; no fusionar con gates pendientes. No iniciar desarrollo funcional ni despliegue por esta anotación.

## Registro para futuras actuaciones

Fecha; fase; rama y commit real; requisito; alcance y archivos; compatibilidad; entorno y pruebas con resultados; seguridad; riesgos; reversión; aceptación y siguiente bloque. No completar retrospectivamente datos desconocidos.

## 2026-12-26 — cierre GOV-01D-FIX01

- PR [#226](https://github.com/jmmpcc/MeshNet-Bot/pull/226) fusionado en main: `e2005b0c77132728b06f555fb14592cbaa6a46a8`.
- Sincronización local reportada por el propietario: fast-forward desde 9c5a86d, HEAD y origin/main coincidentes, ocho documentos presentes, nueve archivos Markdown y 154 inserciones, sin solapamientos. Inventario de cambios locales conservado; no se verificó criptográficamente su contenido.
- Validación documental PASS. Regresión Python y Compose NOT RUN, excepción expresa limitada a esta fusión documental. No acredita aceptación funcional ni despliegue.
- GOV-01 documental completado; GOV-02 vigente. GOV-B01 resuelto. Los restantes bloqueos se mantienen salvo la evidencia de sincronización Git local de GOV-B10; producción no verificada.
- GOV-02A registra este cierre sin cambios de runtime. Siguiente bloque propuesto: CI-01A, diagnóstico de ControlPanel, sujeto a autorización del propietario conforme al ROADMAP. Reversión: revertir únicamente el cambio documental autorizado.

## 2026-12-27 — MC-ADVERT-01/03 (desarrollo y revisión agrupados)

- Base GitHub: `3557d006d3396c1c3a41bf2ac2e4f15df5444e6b`. Rama independiente `feature/meshcore-advert-telegram`; PR #216 y #220 permanecen independientes.
- Requisito: anunciar manualmente desde Telegram el Companion MeshCore conectado al Broker, en Zero Hop o Flood. No recuperar los cambios experimentales de Farmacias.
- Alcance: `source/Meshtastic_Broker.py`, `source/Telegram_Bot_Broker.py`, `tests/test_meshcore_advert.py` y documentación de conexión y continuidad. Controlador independiente dentro del Broker para mantener la detección de imágenes existente; sin cambios de workflows, Compose, dependencias ni configuración.
- Seguridad: administrador en chat privado; confirmación de un solo uso; control loopback, límites, gestión conservadora de incertidumbre y cero reintentos. Respeta la política de ubicación del Companion.
- Evidencia local (Python 3.13.3, Windows, copia exacta de GitHub): 20 pruebas nuevas PASS y 28 regresiones dirigidas PASS (una corrutina sintética dirigida sin loop real por el guard de sockets). Bloqueo de sockets y procesos, sin importar Broker/Bot reales. SDK, radio, Compose, imágenes, regresión integral en Raspberry y despliegue: NOT RUN.
- Siguiente bloque: revisión del Draft y validación en worktree Linux aislado; fusión, publicación y sincronización solo tras aceptación. Reversión: descartar la rama o revertir el commit; conservar imágenes y datos operativos.

## 2026-12-27 — MC-ADVERT-04: validación Linux

- PR #228, commit de código validado: `265bd3994bd1fb8886661c3bb4f9d1e28772108e`.
- Raspberry, evidencia aportada por el propietario: 48/48 pruebas PASS (37,10 s), validación sintáctica, integridad Git y aislamiento reforzado PASS. Sin dispositivos, configuración productiva, servicios, Docker host ni red externa accesibles durante las pruebas. No se efectuaron emisiones.
- El propietario excluye las incidencias de los workflows históricos APRS y ControlPanel del gate de este PR y ordena no ejecutarlos; no se declara CI PASS ni se cierran GOV-B02/B03.
- Pendiente MC-ADVERT-05: fusión, publicación de Broker/Bot, verificación de imágenes y recreación coordinada; aceptación productiva distinta de la simulación. Sin cambios de Compose ni dependencias. El workflow de publicación de main identifica Broker y Bot; usar la etiqueta SHA exacta de la revisión publicada para acreditar el despliegue. Una etiqueta semántica global requiere reconciliar los demás cambios desde v7.0.60, fuera del alcance de este cambio.
