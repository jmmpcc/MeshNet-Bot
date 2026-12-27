# Trazabilidad y evidencias

## GOV-00 — 2026-12-26

Repositorio remoto: `jmmpcc/MeshNet-Bot`; main `9c5a86d4ad4499f8efdeaa5bc7db245687d75b29`. Inventario reportado: 341 archivos, 209 Python, 95 módulos de pruebas, 37 documentos bajo docs y 14 workflows. No son resultados de ejecución de una suite completa.

| Evidencia | Resultado observado en auditoría |
|---|---|
| [GHCR Emergencias](https://github.com/jmmpcc/MeshNet-Bot/actions/runs/50826388279) | PASS, HEAD auditado |
| [Aplicaciones opcionales](https://github.com/jmmpcc/MeshNet-Bot/actions/runs/50826388178) | PASS, 23 pruebas y comprobaciones Compose |
| [Matriz APRS](https://github.com/jmmpcc/MeshNet-Bot/actions/runs/50826385443) | FAIL workflow; causa no determinada |
| [Importación ControlPanel](https://github.com/jmmpcc/MeshNet-Bot/actions/runs/50826383034) | FAIL workflow; inspección estática detectó riesgo de escritura |
| [PR #225](https://github.com/jmmpcc/MeshNet-Bot/pull/225) | Fusionado; evidencia previa: 158 pruebas, 40 subpruebas y 37 regresiones FIRMS reportadas |
| [PR #224](https://github.com/jmmpcc/MeshNet-Bot/pull/224) | Fusionado; release v7.0.60 anterior a #225 |
| Suite completa / producción / RF | NOT RUN en GOV-00 |
| Seguridad integral e historial | NOT RUN; inspección parcial de configuración versionada |

Los PR [#220](https://github.com/jmmpcc/MeshNet-Bot/pull/220) y [#216](https://github.com/jmmpcc/MeshNet-Bot/pull/216) estaban Draft. La protección de main no estaba habilitada. No se verificó estado local ni producción. No reproducir valores de configuración sensible.

## GOV-01A/B/C/D — propuesta documental

Base revalidada mediante API GitHub; árbol completo no truncado y referencias existentes comprobadas. Revisados disparadores de 14 workflows: los nueve archivos Markdown previstos no coinciden con sus filtros automáticos en la rama documental. Regresión Python y Compose: NOT RUN, clon aislado no disponible. GOV-01C permanece parcial; el propietario autorizó crear PR Draft, no fusionar. El commit y PR reales se identifican mediante Git y la ficha del PR; no se atribuye aceptación funcional ni despliegue.

## GOV-01D-FIX01 — cierre efectivo (2026-12-26)

| Control | Evidencia / resultado |
|---|---|
| Fusión documental | [PR #226](https://github.com/jmmpcc/MeshNet-Bot/pull/226), PASS |
| HEAD remoto | `e2005b0c77132728b06f555fb14592cbaa6a46a8`, confirmado mediante API GitHub |
| Diff | 9 Markdown, 154 inserciones, 0 eliminaciones; PASS |
| Referencias internas nuevas | 33/33 PASS |
| Sincronización local | PASS según salida de terminal aportada por el propietario; fast-forward, HEAD y origin/main coincidentes |
| Documentos locales | 8/8 PASS |
| Inventario de cambios locales | PASS; comparación de estado Git, no hash del contenido |
| Regresión Python / Compose | NOT RUN; excepción expresa del propietario para fusión documental |
| Workflows tras fusión | 0 observados en consulta posterior; no certifica ausencia futura |
| Producción / validación física | NOT RUN |

La autorización posterior de fusión sustituye la restricción de no fusionar de la anotación histórica anterior únicamente para PR #226. GOV-01 documental completado, GOV-02 vigente. GOV-02A consolida este registro; no modifica código, servicios, configuración ni datos. CI-01A es el siguiente bloque propuesto, pendiente de decisión del propietario sobre el orden técnico.

## MC-ADVERT — evidencia 2026-12-27

Base `3557d006d3396c1c3a41bf2ac2e4f15df5444e6b`, rama `feature/meshcore-advert-telegram`.
Contratos SDK: MeshCore 2.3.17, API send_advert; no cambios en dependencias.
Pruebas con Python 3.13.3 en Windows: `python -I -S tests/test_meshcore_advert.py -v`
20/20 PASS, más 28/28 regresiones dirigidas (contactos, rutas RX, chunks TX,
comando enviar y UI MeshCore; la prueba RX asíncrona se ejercitó mediante
su corrutina sintética sin loop real para impedir la apertura del socketpair
interno de asyncio). El primer intento del runner de regresión bloqueó ese
socket; no se relajó el aislamiento. Broker/Bot no importados para ejecución;
sockets y subprocess bloqueados, datos y eventos sintéticos. Compilación
de los dos fuentes completos PASS. Suite integral, SDK real, Compose y builds:
NOT RUN. Producción sin intervención. No se certifica recepción por RF;
no se realiza ninguna emisión de prueba. Ver contrato en
[MESHCORE_CONNECTION](../MESHCORE_CONNECTION.md). Los PR existentes y bloqueos
de gobernanza no se cierran ni se mezclan.

### MC-ADVERT-04 — evidencia Linux del propietario

PR #228, código `265bd3994bd1fb8886661c3bb4f9d1e28772108e`: 48 pruebas PASS en 37,10 s.
Commit, aislamiento reforzado mediante namespaces y chroot, sintaxis y regresión
consolidada PASS; cambios locales conservados. No se ejecutó el Broker/Bot real
ni se realizaron emisiones de pruebas; producción y contenedores intactos.
El propietario excluyó los dos workflows históricos fallidos sin jobs de esta
aceptación y ordenó no reejecutarlos. No constituye CI PASS ni resolución de
GOV-B02/B03. Pendiente verificación de publicación y operación tras el rollout.
