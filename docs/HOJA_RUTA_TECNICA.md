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

## 2026-12-27 — FARMA-01 / FARMA-02

- Rama: `fix/farmacias-meshcore-command-resolution`.
- Base: `3557d006d3396c1c3a41bf2ac2e4f15df5444e6b`.
- Incidencia: consultas Farmacias por canal MeshCore
  sin prefijo de remitente resoluble.
- Incorporadas variantes farma, farmacia, farmacias,
  /farma y menciones dirigidas al bot configurado.
- Resolvedor especifico de destinatarios Farmacias.
- Recuperacion de claves publicas desde indices SDK.
- Rechazo de identidades contradictorias y ambiguas.
- Equivalencia de prefijos respaldada por una clave
  publica completa.
- Conservacion del Broker como autoridad.
- Regresion aislada reportada: 149/149 PASS.
- Catalogo de contactos: 30/30 PASS.
- Sin cambios de Compose, servicios ni configuracion.
- Sin emisiones reales durante las pruebas.
- La resolucion por alias no autentica al remitente.
- La aceptacion operativa del nodo nuevo sigue pendiente.
- Reversion: descartar la rama antes de fusionar o
  revertir el commit autorizado despues de fusionar.
- Siguiente bloque: FARMA-03C, revision del PR.
- FARMA-04: despliegue y aceptacion operativa sujetos
  a autorizacion independiente.

## FARMA-03D-FIX03 — 2026-12-27

- Compose base: PASS.
- Compose Raspberry Pi: PASS.
- Compose todos los perfiles: PASS.
- Regresion Python anterior: 149/149 PASS.
- Configuracion operativa intacta.
- Sin emisiones reales.
- Siguiente bloque: FARMA-03E, revision y PR Draft.
- Despliegue y aceptacion operativa pendientes.
