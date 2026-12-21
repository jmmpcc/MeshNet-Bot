# EMERG-DGT-05B / 06 — envío agrupado optativo

El nuevo recorrido de notificación incremental usa `datex_grouping_enabled`
dentro de `notifications.incremental` (booleano JSON). Ausente o false conserva
el recorrido anterior. No activar en la Raspberry productiva hasta completar
las pruebas del bloque D. El estado activo es independiente del modo sombra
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
comprimirse hasta un mensaje: la reducción real se medirá en el bloque D.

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
