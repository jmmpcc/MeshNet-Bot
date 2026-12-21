# EMERG-DGT-04A3 / 04B / 05A — planificación incremental en sombra

## Alcance

Se integra la planificación agrupada en la comprobación incremental, sin
reemplazar las entregas por registro. No se modifica la matriz, categorías,
severidades, filtros de recogida, áreas, canales, transportes ni el dispatcher
APRS. El clasificador DATEX aislado no interviene en la selección de rutas.

El modo experimental sólo se ejecuta si
`notifications.incremental.datex_grouping_shadow` es el booleano JSON
`true`. La configuración existente no lo contiene y no requiere migración.
No activar en producción durante el desarrollo. **El modo sombra no evita
todavía mensajes reales repetidos**: únicamente calcula lo que podría enviarse.

## Ciclo

* Usar exclusivamente los eventos DGT vigentes admitidos por `event_matches`,
  `route_event` y la configuración histórica de canales.
* Agrupar sólo ámbitos DATEX inequívocos; los casos ambiguos siguen en la
  cola histórica.
* Persistir la simulación en `notifications.datex_grouping_shadow`, separada
  de `notifications.incremental` y aprovechando la escritura atómica de
  estado existente. No se transforma `current.json` ni el histórico.
* Si la cola anterior no estaba inicializada, tomar una referencia sin
  publicidad retroactiva. En una instalación existente, reconocer como
  referencia las observaciones históricas que coincidan por ID, hash, estado
  y ruta. Sólo considerar una agrupación históricamente entregada cuando
  consten todos sus miembros, sin pendientes. El hash histórico no demuestra
  la entrega de las medidas DATEX estructuradas: es una referencia de
  migración para la simulación, no confirmación de un mensaje consolidado.
* Un nuevo grupo genera NUEVA; un cambio sustantivo genera ACTUALIZACIÓN
  si se confirmó una entrega del grupo; una desaparición sin evidencia
  terminal no produce FINALIZADA. Una finalización total requiere todos
  los miembros observados explícitamente terminales y aún autorizados.
* Cambios de ID, versión y contador local `missing_fetches` no modifican
  por sí solos la huella semántica. Los miembros del pendiente se refrescan
  sin reiniciar su ventana ni su retroceso.
* Si falla DGT o sólo se comprueba otra fuente, no se ofrecen pendientes
  agrupados como debidos. Si se deshabilita la fuente o las notificaciones,
  cancelar el spool agrupado y tomar nueva referencia al reactivar.
* No hay entrega agrupada automática. Los helpers de confirmación y
  reintento sirven para pruebas aisladas. Los elementos pendientes de
  simulación pueden acumularse: no constituyen una cola de transmisión ni
  sustituyen el límite de envío histórico.

## Validación reproducible

Desde la raíz del worktree de pruebas, no desde la instalación productiva:

```bash
export PYTHONDONTWRITEBYTECODE=1
export DELIVERY_AUDIT_DB="$(mktemp -d)/audit.db"
python3 -m unittest discover -s tools/emergencias_guardia/tests \
  -p 'test_datex_incremental_dgt04b.py' -v
python3 -m unittest discover -s tools/emergencias_guardia/tests -q
git diff --check
```

La prueba de integración usa estado temporal y reemplaza los emisores y
la auditoría por mocks. Los cinco registros de la situación reconstruida
siguen pasando por los emisores históricos simulados; la planificación
en sombra propone dos grupos, sin confirmar ninguna entrega agrupada.

## Bloque posterior

El envío consolidado no se habilitará hasta disponer de formateadores
que preserven las medidas dentro de los límites de cada transporte y de
pruebas de entrega, autorización individual APRS RF/APRS-IS, revalidación
inmediatamente anterior al envío y transición desde la cola anterior.
