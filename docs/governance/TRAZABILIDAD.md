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
