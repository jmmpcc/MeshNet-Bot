# MeshNet ControlPanel v7.0.50

Aplicación web independiente para administrar componentes auxiliares de MeshNet-Bot desde el host. Utiliza manifiestos para describir servicios, archivos de configuración y acciones permitidas.

## Ruta oficial

```text
/home/meshnet/MeshNet-Bot/tools/ControlPanel
```

## Funciones

- estado y acciones sobre servicios systemd y Docker según el modo de despliegue;
- configuración controlada de aplicaciones independientes;
- formularios específicos para farmacias y emergencias;
- consulta de logs y diagnóstico;
- paneles de nodos MeshCore cuando la fuente de datos está disponible;
- protección de operaciones mediante reglas y manifiestos.

## Agrupación DGT (DATEX II) — EMERG-DGT-11

1. Abrir **MeshNet Control** en la red local y habilitar la aplicación Emergencias en el panel.
2. En **Emergencias → Agrupación DGT**, consultar el estado guardado.
3. Marcar o desmarcar **Agrupar avisos DGT**, pulsar **Guardar cambio** y confirmar.
4. El siguiente ciclo de comprobación lee la configuración persistente (normalmente cada dos minutos en Docker). No se reinician los contenedores ni se fuerza una comprobación/envío.
5. Pulsar **Actualizar estadísticas** después de una recogida DGT correcta.

Las instalaciones nuevas mantienen el modo individual por defecto; se respeta la opción que las instalaciones existentes tengan guardada. El interruptor sólo modifica
`notifications.incremental.datex_grouping_enabled` de `config.json`. No activa la
fuente DGT ni los avisos generales, ni cambia áreas, categorías, matriz, rutas,
transportes, modo sombra o colas. En Docker se opera mediante la API de
Emergencias ya instalada (contenedor en ejecución, con acceso Docker del usuario del panel),
sin cambiar permisos del fichero; en systemd se usa la ruta de configuración del panel.
No editar simultáneamente el mismo fichero mediante CLI y panel.

| Indicador | Interpretación |
|---|---|
| Grupos observados | Instantáneas agrupadas observadas por el motor activo |
| Incidencias agrupadas | IDs de incidencias distintos presentes en esas instantáneas |
| Referencias entregadas | Instantáneas semánticas registradas como entregadas, incluida la referencia migrada |
| Pendientes / suspendidos | Grupos en las colas persistidas del motor |
| Última recogida DGT | Fecha del último éxito de la fuente DGT |

Son datos reales de `state.json`, no métricas acumuladas de transmisiones ni
confirmaciones de recepción por radio. Se excluye el modo sombra. Si no existen
datos o no se pueden leer, se indica expresamente en vez de mostrar ceros.
Al desactivar, el motor restaura pendientes individuales tras una recogida DGT
válida; en el caso de una entrega parcial puede repetirse algún destino.
Los avisos de Emergencias permanecen individuales, y las medidas no
representables conservan su recorrido individual.

La organización visual prioriza aplicaciones, deja las operaciones de
mantenimiento y diagnóstico en un desplegable y conserva el histórico,
la respuesta automática y todos los controles anteriores.

Tras actualizar el repositorio, reiniciar únicamente el ControlPanel:

```bash
sudo systemctl restart meshnet-control-panel.service
curl -fsS http://127.0.0.1:8790/health
```

Para validar el estado en la Raspberry, abrir la pestaña, comprobar el valor,
recargar el navegador y comprobar que permanece. No desactivar una instalación
productiva sólo para probar: realizar la reversión en una instalación de pruebas.

## Instalación

```bash
cd /home/meshnet/MeshNet-Bot/tools/ControlPanel
python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
chmod +x install_control_panel_service.sh start_control_panel.sh
sudo ./install_control_panel_service.sh
```

Comprobación:

```bash
sudo systemctl status meshnet-control-panel.service --no-pager
curl -fsS http://127.0.0.1:8790/health
```

## Configuración

La unidad carga opcionalmente:

```text
/home/meshnet/MeshNet-Bot/tools/ControlPanel/.env
```

Valores habituales:

```env
CONTROLPANEL_HOST=0.0.0.0
CONTROLPANEL_PORT=8790
```

No exponer el panel directamente a Internet. Usar firewall, proxy autenticado o VPN cuando se acceda fuera de la LAN.

## Servicio systemd

```bash
sudo systemctl restart meshnet-control-panel.service
sudo systemctl stop meshnet-control-panel.service
sudo systemctl start meshnet-control-panel.service
journalctl -u meshnet-control-panel.service -f
```

## Reinstalación del servicio

```bash
cd /home/meshnet/MeshNet-Bot/tools/ControlPanel
sudo systemctl disable --now meshnet-control-panel.service
sudo rm -f /etc/systemd/system/meshnet-control-panel.service
sudo ./install_control_panel_service.sh
```

## Manifiestos

Directorio:

```text
tools/ControlPanel/manifests/
```

Cada manifiesto debe identificar con precisión:

- aplicación y ruta base;
- archivo `.env` administrado;
- unidades systemd permitidas;
- campos editables y validación;
- acciones de diagnóstico.

No añadir acciones arbitrarias de shell desde datos aportados por el navegador.

## Página vacía o error 500

```bash
journalctl -u meshnet-control-panel.service -n 200 --no-pager
cd /home/meshnet/MeshNet-Bot/tools/ControlPanel
.venv/bin/python -m py_compile control_panel.py web_admin.py aprs_category_matrix.py
.venv/bin/python -m unittest discover -s tests -p 'test_*.py'
```

Después de resolver conflictos Git, buscar marcadores:

```bash
grep -RInE '^(<<<<<<<|=======|>>>>>>>)' .
```

## Permisos

La unidad se ejecuta como `meshnet`. Las operaciones privilegiadas deben limitarse mediante las reglas instaladas por el proyecto. No ejecutar el servidor web completo como `root`.

## Pruebas

```bash
cd /home/meshnet/MeshNet-Bot
python3 -m pytest tests/test_emergency_aprs_category_matrix_v7050.py -v
python3 -m pytest tools/ControlPanel/tests/test_web_admin.py tests/test_delivery_audit_v7048.py -v
```

## Actualización

La actualización general debe hacerse con el actualizador coordinado del proyecto:

```bash
cd /home/meshnet/MeshNet-Bot
git switch main
git pull --ff-only
./scripts/update_meshnet.sh
```

Si sólo se está reinstalando ControlPanel:

```bash
cd /home/meshnet/MeshNet-Bot/tools/ControlPanel
.venv/bin/pip install -r requirements.txt
sudo ./install_control_panel_service.sh
sudo systemctl restart meshnet-control-panel.service
```

## Matriz de propagación y salidas APRS

En **Emergencias → Propagación**, Baja/Media/Alta/Crítica conservan las reglas
Mesh por categoría y severidad. Las columnas APRS-IS y APRS RF autorizan de
forma independiente categorías de las rutas EMERG, METEO y SERV.

Al guardar la matriz, se modifica `notifications.secondary_transports` en
el config.json efectivo: `bot_data/emergencias_guardia/config.json` en Docker,
o `tools/emergencias_guardia/data/config.json` en systemd, salvo una ubicación
personalizada. Ejemplo de fragmento (no sustituir el archivo completo):

```json
{
  "notifications": {
    "secondary_transports": {
      "aprsis": ["road_closed", "snow"],
      "aprs_rf": ["road_closed"]
    }
  }
}
```

| Categoría | APRS-IS | APRS RF |
|---|---|---|
| Carretera cerrada | Activado | Activado |
| Nieve | Activado | Desactivado |

Una lista vacía bloquea ese transporte. Guardar categorías no requiere
reiniciar Docker: se aplican al volver a cargar la configuración.

**Prioridad:** matriz persistente > listas antiguas en el .env >
comportamiento histórico si tampoco existen las variables.
Para instalaciones antiguas, las variables siguen siendo compatibles:

```dotenv
EMERGENCIAS_APRSIS_CATEGORIES=road_closed,snow
EMERGENCIAS_APRS_RF_CATEGORIES=road_closed
```

Sin autorizaciones explícitas se conserva la elegibilidad histórica de EMERG;
METEO y SERV requieren autorización explícita en la columna correspondiente.
En la primera edición revise ambas columnas antes de guardar: se convierten
en autorizaciones explícitas. Una selección vacía prevalece sobre el entorno.

La matriz no activa el gateway ni rebaja mínimos:
`APPS_APRS_ENABLED`, `APPS_APRS_ALLOWED_SOURCES`,
`EMERGENCIAS_APRS_ENABLED`, los interruptores específicos de cada transporte
y `APRSIS_EMERGENCY_BULLETIN_MIN_LEVEL` /
`EMERGENCIAS_APRS_RF_MIN_LEVEL` siguen aplicándose.

APRS continúa como entrega secundaria: requiere superar los filtros Mesh y
que el broker acepte la entrega; no es una cola autónoma si Mesh está
deshabilitado. Los grupos DATEX II se evalúan una vez por grupo confirmado.
No se modifica el historial, fuentes ni agrupación al guardar las categorías.

## Mensajes emitidos — v7.0.48

El ControlPanel incorpora un journal común de entregas en `bot_data/delivery_audit.db`.
La pantalla **Mensajes emitidos** agrupa por operación lógica y muestra fecha/hora,
aplicación, fuente, mensaje, transportes y resultado. Al desplegar una fila se ve
el detalle de cada entrega física. Los filtros permiten seleccionar aplicación,
fuente, medio, resultado y periodo, con exportación CSV.

La auditoría es estrictamente best-effort: una avería, bloqueo o falta de permisos
en SQLite nunca invalida ni retrasa el envío original de la aplicación.


## Perfiles Docker opcionales

Cuando `COMPOSE_PROFILES` del `.env` raíz contiene `farmacias` o
`emergencias`, ControlPanel selecciona automáticamente las acciones Docker de
esa aplicación. En instalaciones sin esos perfiles conserva las acciones
systemd históricas.

En modo Docker:

- Farmacias edita los canales en el `.env` raíz.
- Emergencias usa `bot_data/emergencias_guardia/config.json` y el `.env` raíz.
- Los comandos operativos se ejecutan dentro del contenedor correspondiente.
- Los botones iniciar/detener/reiniciar actúan sobre Docker Compose.
- El panel sigue accesible en `http://IP_RASPBERRY:8790`.
- Las APIs opcionales pueden consultarse desde la LAN en los puertos 8788/8789
  cuando su perfil está activo y *_API_BIND_HOST=0.0.0.0.

El cambio de `COMPOSE_PROFILES` requiere reiniciar ControlPanel para que vuelva
a cargar los manifiestos con el modo de despliegue correcto.

`COMPOSE_PROFILES` sólo decide si las aplicaciones opcionales están disponibles
en modo Docker. No significa que estén arrancadas. La selección operativa de
contenedores se controla mediante `MESHNET_DOCKER_SERVICES` o, si esa variable
está vacía, por el conjunto de servicios que ya estaba `running`.

ControlPanel no sustituye esta política de arranque: sus botones actúan únicamente
sobre la aplicación solicitada.
