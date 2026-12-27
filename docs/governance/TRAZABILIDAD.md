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

## FARMA-02K.3 — 2026-12-27

Base Git: `3557d006d3396c1c3a41bf2ac2e4f15df5444e6b`.

Entorno reportado: Raspberry Pi, Python 3.13.5.
Worktree independiente de produccion.

| Control | Resultado reportado |
|---|---|
| Regresion consolidada | 149/149 PASS |
| Catalogo de contactos | 30/30 PASS |
| Equivalencia de prefijos | PASS |
| Identidades contradictorias | PASS |
| Aislamiento reforzado | PASS |
| Validacion sintactica | PASS |
| Alcance autorizado | PASS |
| Integridad diff | PASS |
| Emisiones reales | Ninguna reportada |
| Servicios operativos | No reiniciados |
| Compose config | NOT RUN |
| Suite completa del repositorio | NOT RUN |
| Aceptacion fisica y operativa | NOT RUN |
| Despliegue | NOT RUN |

Pruebas mediante pytest, AST, fixtures y transportes
simulados, con aislamiento mediante namespaces,
chroot, repositorio de solo lectura y datos temporales.

La evidencia procede de resultados de terminal
aportados por el propietario.

La resolucion por alias identifica un posible
destinatario conocido, pero no autentica al emisor.

### Huellas del codigo preparado para consolidacion

Las siguientes huellas se calculan durante el cierre.
No sustituyen una comparacion independiente con las
huellas de la ejecucion de pruebas anterior.

- `source/Meshtastic_Broker.py`: `43aced2e513f5494f076df43238ac6fd103b82d6232eb772fb8aa32b66cf76fc`
- `source/farmacias_commands.py`: `c38aad0adebfa84e93027e1ce3ed9207c07e216a6987c5906049270c92fdbf99`
- `tests/test_automatic_meshcore_tx_scope.py`: `3ff6eb25813d7a7f9d25438e7ab39ea34c23b969e40260ec6ca14d8c9e0b7069`
- `tests/test_farmacias_contact_catalog.py`: `23a4a9106e560562c1e2f2813b5aa74d3764f1162d7e318397383bbed7bdfe7a`
- `tests/test_farmacias_broker_integration.py`: `b6a136cc7fd5be406c8c193d7ef0f780b88c11906911c3ccca28ab28c7dfc026`
- `tests/test_farmacias_meshcore_resolution.py`: `19f078fdaf02586217bbae07ea87a870f0e699be135f42be679692f0ee4c41d6`

## FARMA-03D-FIX03 — 2026-12-27

Validacion reportada sobre el commit:
`4d5776eff77fde75b0ab361aa4215ecb11577830`.

Entorno: Docker Compose v5.1.4.

| Control | Resultado |
|---|---|
| Compose base | PASS |
| Compose Raspberry Pi | PASS |
| Compose todos los perfiles | PASS |
| Regresion Python anterior | 149/149 PASS |
| Aislamiento de red | PASS |
| Acceso al daemon Docker operativo | Bloqueado |
| Acceso a dispositivos fisicos | Bloqueado |
| Archivos de entorno | Sinteticos |
| Credenciales operativas | No utilizadas |
| Contenedores reiniciados | Ninguno |
| Emisiones reales | Ninguna reportada |
| Aceptacion operativa | NOT RUN |

Las advertencias por variables vacias son esperadas
en el entorno sintetico.

La validacion Compose acredita la estructura de
configuracion, no el funcionamiento en produccion.

La publicacion y fusion quedan sujetas a revision
de automatismos y autorizacion expresa.
