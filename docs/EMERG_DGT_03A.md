# EMERG-DGT-03A — Extracción DATEX II

## Alcance

Fase aislada sobre `b2d98fd`, sin habilitar notificaciones ni cambiar su
clasificación, matriz, rutas, identificadores o hashes. No requiere dependencias
nuevas ni cambios de configuración. No fusionar o desplegar aisladamente antes
de completar las fases de clasificación, consolidación y migración.

El parser conserva en `Event.metadata` los campos explícitos disponibles:

| Clave | Contenido |
|---|---|
| `datex_record_type` | Tipo original (ya existente) |
| `datex_situation_id` | ID de situación padre, si está presente |
| `datex_record_version` | Versión del registro |
| `datex_locations` | Referencias de ubicación, carretera, sentidos, calzadas, carriles y extremos TPEG |
| `datex_restrictions` | Valores originales de las medidas de circulación conocidas, incluyendo el límite temporal |
| `datex_vehicle_conditions` | Grupos de características del vehículo, conservando su estructura |
| `datex_cause` | Causa y tipo de condición ambiental |

Los campos nuevos son aditivos: se persisten al recibir nuevos registros o
actualizaciones de la fuente y pueden aparecer en respuestas que serializan
metadatos de Event. No se modifican los registros históricos ni el esquema de
estado de notificaciones. No se añade agrupación ni interpretación en esta fase.
Las extensiones DATEX II que no estén contempladas siguen sin normalizarse; no
deben inferirse sus condiciones. Los campos ausentes no se inventan.

La prueba reconstruida de EMERG-DGT-02C conserva los cinco ID, el tramo 470–480,
los dos sentidos, las condiciones de pesados/autobuses y las medidas de cadenas
o neumáticos de invierno, 30 km/h y prohibición de adelantamiento. Comprueba
también los cinco raw_hash observados en producción en EMERG-DGT-02B.

## Validación sin emisión

Desde la raíz de la copia de trabajo:

```bash
python3 -m unittest discover -s tools/emergencias_guardia/tests -p test_datex_metadata_dgt03a.py -v
python3 -m unittest discover -s tools/emergencias_guardia/tests -q
git diff --check
```

Las pruebas usan XML local reconstruido y almacenamiento temporal; no consultar
la fuente DGT ni iniciar servicios para validar esta fase. La deduplicación por
metadatos y su migración de estado quedan expresamente pendientes de DGT-04.
