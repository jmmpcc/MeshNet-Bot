# EMERG-DGT-05B / 06 — envío agrupado optativo

El nuevo recorrido de notificación incremental usa `datex_grouping_enabled`
dentro de `notifications.incremental` (booleano JSON). Ausente o false conserva
el recorrido anterior. Activar en producción sólo tras actualizar el código, respaldar el estado y verificar una recogida correcta. El estado activo es independiente del modo sombra
del bloque B. No activar ambos a la vez salvo para diagnóstico.

Se mantienen intactos la recogida territorial, categorías, severidades, matriz,
rutas, configuración de canales y dispatcher. No se modifican los formatos de
consulta o difusión manual. Sólo se agrupan DGT METEO y SERVICIOS cuyo tramo y
medidas pueden representarse sin perder información. Los registros de la ruta
EMERGENCIAS conservan su entrega individual y las autorizaciones y boletines
APRS RF/APRS-IS (incluida voz). Es deliberado: el gateway usa identificadores
individuales para su ciclo de publicación y finalización, y la auditoría real
no mostró reducción en dicha ruta. No se habilita ninguna nueva salida APRS.

El formato exige un ámbito inequívoco, categoría/severidad/verificación
homogéneas y medidas explícitas conocidas. Se conserva el municipio cuando
cabe y el mapa únicamente si cabe entero. Se limita a 140 bytes o al máximo
configurado si es inferior. No se recortan restricciones; ante condiciones
desconocidas, comentario libre, vigencia final explícita o espacio insuficiente
se conserva la notificación individual. Las traducciones son deliberadamente
limitadas. No se interpreta una restricción de determinados vehículos como
un cierre total.

El spool agrupado revalida individualmente cada miembro antes de enviar.
Usa la ventana, retroceso y máximo por ruta/acción configurados. Cada ACK
positivo del broker se guarda antes de continuar a otro destino. Una pérdida
de ACK no permite garantizar entrega exactamente una vez por radio. Los
pendientes se suspenden ante exclusiones y la fuente DGT fallida no autoriza
envíos agrupados. Al revertir a la cola histórica se recuperan pendientes
semánticos; revertir durante una entrega parcial puede repetir un destino.
No se afirma que todas las agrupaciones potenciales de la auditoría puedan
comprimirse hasta un mensaje: la auditoría DGT-07 mide una instantánea, no el tráfico diario ni el tiempo de aire.

## Validación

Desde un worktree de pruebas (nunca producción):
```bash
export PYTHONDONTWRITEBYTECODE=1
export DELIVERY_AUDIT_DB="$(mktemp -d)/audit.db"
python3 -m unittest discover -s tools/emergencias_guardia/tests -p 'test_datex_delivery_dgt06.py' -v
python3 -m unittest discover -s tools/emergencias_guardia/tests -q
git diff --check
```

Las pruebas usan estado temporal, broker y dispatcher simulados. No emiten RF
ni publican boletines. La situación reconstruida de Yebra de Basa genera dos
mensajes (tres medidas METEO y dos medidas SERVICIOS); se verifica además
cambio de ID, cambio de velocidad sin cambio de raw_hash, revocación de matriz,
cierre parcial/total, recuperación de destino fallido, vuelta a notificación
individual y preservación de la entrega secundaria original.

## Resultados de aceptación (21 de diciembre de 2026)

- Regresión en Raspberry: 133/133; entrega y migración: 17/17.
- DGT-07: 8/8; 77 mensajes individuales frente a 41, 9548 frente a
  5172 bytes de texto. Emergencias 13/13, Meteo 40/16, Servicios 24/12.
- DGT-09: 12/12; 141 eventos enriquecidos, 25 grupos históricos reconocidos,
  cero retransmisiones y cero transmisiones reales. No había FIN pendientes
  en esa instantánea; su conservación se verificó con cinco FIN simulados.
- Advertencias SQLite preexistentes y retención histórica quedan fuera del PR.

Ejemplo de METEO (122 bytes):

    NUEVA · METEO
    ALTA · NIEVE
    A-1602 km 0-21 (ambos)
    Ansó
    Cadenas o neum. invierno oblig.; Máx. 30 km/h; No adelantar
    DGT

## Activación y reversión

1. Verificar la revisión desplegada y los servicios Compose efectivos.
2. Respaldar config.json y state.json con permisos privados, sin escritores
   concurrentes. No borrar current.json, observed, delivered ni pending.
3. Actualizar sólo los servicios de Emergencias afectados; mantener el flag
   ausente o false durante la primera recogida correcta.
4. Editar exclusivamente notifications.incremental.datex_grouping_enabled
   a true (booleano), conservando el resto de config.json. Mantener
   datex_grouping_shadow en false. Coordinar la escritura con el servicio.
5. Comprobar la recogida DGT correcta, el estado datex_grouping_active,
   los pendientes y las aceptaciones del broker. No forzar difusión manual.
6. Para revertir, poner el flag en false y permitir una recogida DGT correcta
   con el código nuevo para recuperar pendientes individuales. No restaurar
   un estado antiguo sobre entregas posteriores: puede provocar repeticiones.

El límite de lote se aplica por separado a la cola agrupada y a la individual;
la suma puede superar el máximo histórico por ruta/acción. La conservación
de FIN históricos se corrige en el recorrido optativo DGT. La entrega por
radio no está garantizada por la aceptación del broker.
