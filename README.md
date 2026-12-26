# MeshNet-Bot “The Boss” — guía actual de instalación y operación

MeshNet-Bot integra **MeshCore**, **Meshtastic**, **APRS RF/APRS-IS**, Telegram, correo electrónico, BBS, ControlPanel y aplicaciones opcionales como Farmacias y Emergencias.

> Esta README describe la operación actual de `main`. Los documentos con versión antigua o sufijo `_old` se conservan como histórico y no deben prevalecer sobre esta guía, `docs/OPERATIONS.md` o el README específico de cada componente.

## Arquitectura actual

| Servicio / componente | Ejecución | Función |
|---|---|---|
| `broker` / `meshnet-broker` | Docker | Núcleo de comunicaciones MeshCore/Meshtastic, colas, control y Channel Gateway |
| `bot` / `meshnet-bot` | Docker | Telegram, escucha, administración, tareas y consultas |
| `aprs` / `meshnet-aprs` | Docker | KISS, APRS RF, APRS-IS, iGate y pasarela Mesh/APRS |
| `email-to-mesh` | Docker opcional | IMAP/SMTP ↔ malla |
| `bridgehub-bc` | Docker opcional | Puentes externos |
| `farmacias` | Docker opcional, perfil `farmacias` | API de Farmacias de Guardia |
| `farmacias-check` | Docker opcional, perfil `farmacias` | Comprobación periódica |
| `farmacias-daily` | Docker opcional, perfil `farmacias` | Envío diario |
| `emergencias` | Docker opcional, perfil `emergencias` | API y estado de Emergencias |
| `emergencias-check` | Docker opcional, perfil `emergencias` | Actualización periódica de fuentes |
| ControlPanel | systemd en host | Panel web; detecta automáticamente si Farmacias/Emergencias operan por Docker |
| Voice RF Gateway | systemd en host | Síntesis/flujo de voz según configuración |

Las antiguas unidades systemd de Farmacias/Emergencias se mantienen únicamente para compatibilidad con instalaciones legacy. **No deben permanecer activas a la vez que sus equivalentes Docker.**

## Documentación

| Documento | Uso |
|---|---|
| [docs/OPERATIONS.md](docs/OPERATIONS.md) | Operación diaria, actualización, selección y arranque Docker |
| [docs/OPTIONAL_APPS_DOCKER.md](docs/OPTIONAL_APPS_DOCKER.md) | Farmacias/Emergencias en Docker y migración desde systemd |
| [docs/RADIO_PROFILES.md](docs/RADIO_PROFILES.md) | `meshcore_only`, Meshtastic y perfiles mixtos |
| [docs/BROKER_README.md](docs/BROKER_README.md) | Broker |
| [docs/BOT_README.md](docs/BOT_README.md) | Bot Telegram |
| [docs/APRS_GATEWAY.md](docs/APRS_GATEWAY.md) | APRS |
| [docs/EMAIL_TO_MESH.md](docs/EMAIL_TO_MESH.md) | Correo ↔ malla |
| [tools/ControlPanel/README.md](tools/ControlPanel/README.md) | ControlPanel |
| [tools/farmacias_guardia/README.md](tools/farmacias_guardia/README.md) | Farmacias |
| [tools/emergencias_guardia/README.md](tools/emergencias_guardia/README.md) | Emergencias |
| [docs/README.md](docs/README.md) | Índice documental completo |

## Correo electrónico ↔ malla: Docker `email-to-mesh`

La pasarela opcional `meshnet-email-to-mesh` permite reenviar asuntos
autorizados de IMAP a Meshtastic/MeshCore y enviar correo SMTP desde
la malla, Telegram o CLI. Utiliza **la imagen GHCR del broker** y
comparte su espacio de red; no necesita una imagen independiente.

Para habilitarla, conservar los servicios actuales de `.env` y agregar
`email-to-mesh` a `MESHNET_DOCKER_SERVICES`. Configurar IMAP,
remitentes autorizados y, si se desea envío, SMTP. Ver la
**[guía Docker completa con ejemplos, pruebas y solución de problemas](docs/EMAIL_TO_MESH.md#11-instalación-y-puesta-en-marcha-docker-raspberry-pi)**.

La administración desde Telegram está explicada en la **[guía paso a paso de comandos `/mail*`](docs/EMAIL_TO_MESH.md#12-guía-detallada-de-telegram-contactos-y-comandos-mail)**: alta, listado, edición, borrado, envío, respuestas y errores.

Ejemplos desde la malla: `[mail] lista`, `[mail] contacto mensaje`.
Los asuntos entrantes `[ch3] Aviso` y `[ch2]M Aviso` enrutan a
Meshtastic y MeshCore respectivamente.

## Instalación base

```bash
sudo apt update
sudo apt install -y git curl python3 python3-venv python3-pip netcat-openbsd
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"
```

Cierre sesión y vuelva a entrar para aplicar el grupo Docker.

```bash
cd /home/meshnet
git clone https://github.com/jmmpcc/MeshNet-Bot.git
cd /home/meshnet/MeshNet-Bot
cp .env_example .env
nano .env
python3 scripts/radio-profile-check
```

## Configuración Docker: concepto clave

MeshNet-Bot separa **disponibilidad** de **selección de arranque**.

### 1. `COMPOSE_PROFILES`: qué aplicaciones opcionales están disponibles

Ejemplo:

```env
COMPOSE_PROFILES=farmacias,emergencias
```

Esto hace visibles los perfiles, pero **no significa que deban arrancarse automáticamente**.

### 2. `MESHNET_DOCKER_SERVICES`: qué servicios debe administrar el actualizador

Ejemplo de núcleo + Farmacias + Emergencias:

```env
MESHNET_DOCKER_SERVICES=broker,bot,aprs,farmacias,farmacias-check,farmacias-daily,emergencias,emergencias-check
```

Ejemplo de núcleo mínimo:

```env
MESHNET_DOCKER_SERVICES=broker,bot,aprs
```

Si `MESHNET_DOCKER_SERVICES` está vacío o no existe, `scripts/update_meshnet.sh` detecta los servicios Compose que ya estaban `running` y actualiza/recrea únicamente esos mismos.

### Configuración obligatoria recomendada antes de actualizar o reiniciar

**Defina `MESHNET_DOCKER_SERVICES` expresamente en el archivo `.env`** con los servicios que quiere mantener activos. Esto es especialmente importante si va a realizar una parada completa o si utiliza el arranque automático de systemd: el modo `--startup-only` **exige** esta variable.

Los nombres son **los de los servicios Compose**, no los nombres de contenedor `meshnet-*`:

| Nombre en `MESHNET_DOCKER_SERVICES` | Función | Perfil necesario | Dependencias que también deben seleccionarse |
| --- | --- | --- | --- |
| `broker` | Comunicaciones MeshCore/Meshtastic, control y BBS | Ninguno | — |
| `bot` | Bot Telegram | Ninguno | `broker` |
| `aprs` | Pasarela APRS RF/APRS-IS | Ninguno | `broker` |
| `email-to-mesh` | Correo IMAP/SMTP hacia/desde malla | Ninguno | `broker`; configurar correo según [guía](docs/EMAIL_TO_MESH.md) |
| `bridgehub-bc` | Bridge externo | Ninguno | `broker` |
| `farmacias` | API de farmacias de guardia | `farmacias` | `broker` |
| `farmacias-check` | Comprobaciones periódicas de farmacias | `farmacias` | `broker,farmacias` |
| `farmacias-daily` | Envíos diarios de farmacias | `farmacias` | `broker,farmacias` |
| `emergencias` | API de emergencias | `emergencias` | `broker` |
| `emergencias-check` | Recogida y notificación de incidencias | `emergencias` | `broker,emergencias` |

Edite el archivo existente, **sin sustituir ni borrar el resto de sus claves**:

```bash
cd ~/MeshNet-Bot
nano .env
```

Ejemplos; **elija solamente uno**, adaptándolo a su instalación:

```dotenv
# Instalación básica: solo los servicios principales
MESHNET_DOCKER_SERVICES=broker,bot,aprs
# COMPOSE_PROFILES puede quedar sin definir si no hay aplicaciones opcionales
```

```dotenv
# Núcleo + Farmacias; los tres procesos de Farmacias quedan seleccionados
COMPOSE_PROFILES=farmacias
MESHNET_DOCKER_SERVICES=broker,bot,aprs,farmacias,farmacias-check,farmacias-daily
```

```dotenv
# Núcleo + Emergencias, sin Farmacias
COMPOSE_PROFILES=emergencias
MESHNET_DOCKER_SERVICES=broker,bot,aprs,emergencias,emergencias-check
```

```dotenv
# Instalación con ambas aplicaciones
COMPOSE_PROFILES=farmacias,emergencias
MESHNET_DOCKER_SERVICES=broker,bot,aprs,farmacias,farmacias-check,farmacias-daily,emergencias,emergencias-check
```

Para añadir `email-to-mesh` o `bridgehub-bc`, incorpore sus nombres al valor de `MESHNET_DOCKER_SERVICES` **manteniendo `broker`**. Descargar una imagen no habilita por sí solo su servicio ni configura sus credenciales. Para Farmacias/Emergencias, además de seleccionar los servicios y perfiles, siga la [guía de configuración de aplicaciones opcionales](docs/OPTIONAL_APPS_DOCKER.md) y evite duplicar servicios legacy systemd.

Revise los valores sin revelar contraseñas:

```bash
grep -E '^(COMPOSE_PROFILES|MESHNET_DOCKER_SERVICES|BROKER_STARTUP_GRACE_SECONDS|DOCKER_SERVICE_START_TIMEOUT_SECONDS)=' .env
docker compose -f docker-compose.rpi.yml config --services
```

**Si `MESHNET_DOCKER_SERVICES` no está definido:** una actualización normal intenta detectar **solo** los contenedores Compose que ya estaban `running`; si antes se ejecutó `docker compose down`, no encontrará servicios para arrancar. El modo `--startup-only` rechaza expresamente esa configuración. Por ello, **no use `down` como primer paso para actualizar**.

## Arranque secuencial seguro

El actualizador no levanta todos los contenedores a la vez. Cuando `broker` está seleccionado:

1. arranca `broker`;
2. espera el periodo de estabilización;
3. comprueba que continúa `running`;
4. arranca los restantes uno por uno;
5. comprueba cada servicio antes de continuar;
6. aborta la secuencia si alguno no queda operativo.

Variables:

```env
BROKER_STARTUP_GRACE_SECONDS=60
DOCKER_SERVICE_START_TIMEOUT_SECONDS=60
```

El arranque se realiza con `--no-deps` para impedir que Compose inicie servicios no seleccionados de forma implícita.

## Primera puesta en marcha

Defina primero los servicios que desea. Ejemplo:

```env
COMPOSE_PROFILES=farmacias,emergencias
MESHNET_DOCKER_SERVICES=broker,bot,aprs,farmacias,farmacias-check,farmacias-daily,emergencias,emergencias-check
BROKER_STARTUP_GRACE_SECONDS=60
DOCKER_SERVICE_START_TIMEOUT_SECONDS=60
```

Después:

```bash
cd /home/meshnet/MeshNet-Bot
./scripts/update_meshnet.sh
```

Estado:

```bash
docker compose -f docker-compose.rpi.yml ps
```

## Arrancar un servicio manualmente

Para activaciones puntuales puede arrancarse explícitamente un servicio. No use un `up -d` global.

```bash
docker compose -f docker-compose.rpi.yml --profile farmacias up -d --no-deps farmacias
docker compose -f docker-compose.rpi.yml --profile emergencias up -d --no-deps emergencias
```

Para servicios dependientes, asegúrese primero de que sus dependencias ya están activas.

## Detener un servicio

```bash
docker compose -f docker-compose.rpi.yml stop emergencias-check
docker compose -f docker-compose.rpi.yml stop farmacias-daily
```

Al quedar apagado, una actualización futura no lo volverá a iniciar si `MESHNET_DOCKER_SERVICES` está vacío. Si existe una lista explícita, elimínelo también de esa lista.

## Actualización oficial de Docker (sin `down` previo)

**No ejecute `docker compose down` antes de actualizar.** El actualizador ya realiza `git pull --ff-only` (cuando el árbol versionado está limpio), descarga con `docker compose pull` las imágenes seleccionadas, arranca primero el broker y luego los servicios dependientes, uno a uno, y verifica que queden en estado `running`.

Configure **antes** `MESHNET_DOCKER_SERVICES` en `.env` como se explica arriba. Desde el directorio del repositorio:

```bash
cd ~/MeshNet-Bot
git status --short
cp -p .env "$HOME/meshnet.env.backup"
cp -a bot_data "$HOME/meshnet.bot_data.backup"
./scripts/update_meshnet.sh
docker compose -f docker-compose.rpi.yml ps
```

Si existen cambios locales **versionados**, el script **no los elimina**: omite el `git pull` y continúa con Docker; en ese caso, deberá revisar más adelante la sincronización de Git. Los archivos no versionados y las credenciales también deben protegerse con las copias pertinentes.

**No hace falta un `docker compose pull` adicional**, porque el script ya descarga las imágenes elegidas. Tampoco se debe hacer un `up -d` global: la secuencia controlada evita iniciar servicios que no se han solicitado. `--startup-only` sirve exclusivamente para **arrancar desde imágenes locales sin Git ni descarga**, y requiere la lista `MESHNET_DOCKER_SERVICES`.

Las bases SQLite, JSON e históricos situados en `./bot_data` persisten gracias al montaje `./bot_data:/app/bot_data`, aunque se recreen contenedores. `.env` reside en el host y no se reemplaza por `pull`. **No** utilice `down -v`, borre `bot_data` ni cambie la carpeta de instalación. La persistencia de archivos no sustituye una copia de seguridad ante posibles migraciones de esquema.

Para conocer todas las opciones operativas, consulte [docs/OPERATIONS.md](docs/OPERATIONS.md).

**No usar como procedimiento normal:**

```text
docker compose up -d
docker compose up -d --remove-orphans
```

Ambos pueden alterar la selección operativa de servicios. El actualizador coordinado existe precisamente para conservarla.

## Farmacias y Emergencias en Docker

URLs internas del broker:

```env
FARMACIAS_SERVICE_URL=http://farmacias:8788/query
EMERGENCIAS_SERVICE_URL=http://emergencias:8789/query
```

Publicación LAN, si se desea:

```env
FARMACIAS_API_BIND_HOST=0.0.0.0
FARMACIAS_API_PORT_HOST=8788
EMERGENCIAS_API_BIND_HOST=0.0.0.0
EMERGENCIAS_API_PORT_HOST=8789
```

Comprobación local:

```bash
curl -fsS http://127.0.0.1:8788/health && echo
curl -fsS http://127.0.0.1:8789/health && echo
```

Los datos persistentes están en:

```text
bot_data/farmacias_guardia
bot_data/emergencias_guardia
```

El actualizador migra datos legacy sólo cuando el destino está vacío; no sobrescribe datos Docker existentes.

## Emergencias + APRS-IS: instalación portable y verificación

En Docker, los servicios `farmacias`, `farmacias-check`, `farmacias-daily`,
`emergencias` y `emergencias-check` usan el gateway APRS por UDP 9464
mediante `APRS_CTRL_HOST: ${APPS_APRS_CTRL_HOST:-broker}`.
El destino predeterminado es `broker`; puede personalizarse con
`APPS_APRS_CTRL_HOST` en el .env general. No cambie
`APRS_CTRL_HOST` globalmente: bot y APRS comparten el namespace del broker
y conservan su loopback. El comprobador de Emergencias conserva además
`BROKER_CTRL_HOST=broker` (TCP 8766). Consulte
[la guía completa de topología Docker](docs/OPTIONAL_APPS_DOCKER.md#conectividad-de-emergencias-con-broker-y-aprs-en-docker-v7060)
para los detalles de seguridad, persistencia y compatibilidad systemd.

**ControlPanel → Emergencias → Propagación:** las columnas APRS-IS y APRS RF
autorizan por separado categorías de EMERG, METEO y SERV. Al guardar la matriz,
`notifications.secondary_transports` del config.json persistente prevalece
sobre las listas antiguas del .env. Se aplica al recargar la configuración,
sin recrear Docker. Se conservan los interruptores generales, los niveles
mínimos y la aceptación previa de Mesh. Las incidencias DATEX II agrupadas
generan una evaluación APRS por grupo confirmado, no una por medida.

Para desplegar esta corrección en instalaciones existentes, espere a la
imagen de Emergencias publicada en GHCR y utilice el actualizador oficial
con los servicios seleccionados, recreando los contenedores opcionales
afectados para que adopten el nuevo destino. No habilite servicios ni
emisiones de Farmacias que estuvieran desactivados.
[Configuración detallada de la matriz](tools/ControlPanel/README.md#matriz-de-propagación-y-salidas-aprs).

Los pasos siguientes son un diagnóstico particular del comprobador,
no una actualización completa de los cinco servicios.

El host del broker se adapta **en memoria** cuando existe
`BROKER_CTRL_HOST`, sin sustituir el contenido persistido en
`bot_data/emergencias_guardia/config.json`. Por eso una instalación nueva
no necesita modificar ese JSON a mano.

Tras actualizar el repositorio, **espere a que GitHub Actions publique** la
imagen `ghcr.io/jmmpcc/meshnet-bot-emergencias:latest`. Compruebe la ejecución
[Build & Push Docker images to GHCR](https://github.com/jmmpcc/MeshNet-Bot/actions/workflows/build-ghcr.yml)
y verifique localmente el contenido *antes de recrear* producción:

```bash
cd /home/meshnet/MeshNet-Bot
docker compose -f docker-compose.rpi.yml --profile emergencias pull emergencias-check
docker run --rm --entrypoint python ghcr.io/jmmpcc/meshnet-bot-emergencias:latest -c '
from pathlib import Path
base = Path("/app/tools/emergencias_guardia")
assert "def parse_check_output" in (base / "emergencias_check_log.py").read_text()
assert "broker_host = os.getenv" in (base / "emergencias/config.py").read_text()
print("IMAGEN EMERGENCIAS ACTUALIZADA: OK")
'
```

**Solo si la comprobación imprime OK**, y siempre que los servicios necesarios
ya estén en marcha, puede recrearse exclusivamente el comprobador:

```bash
docker compose -f docker-compose.rpi.yml --profile emergencias \
  up -d --no-deps --force-recreate emergencias-check
docker exec meshnet-emergencias-check python -c '
import os
from tools.emergencias_guardia.emergencias.config import load_config
print("BROKER EFECTIVO:", load_config(create=False)["notifications"]["broker"]["host"])
print("APRS CONTROL:", os.getenv("APRS_CTRL_HOST"))
'
```

El broker debe ser `broker`; el destino APRS será `broker` por defecto o el valor personalizado de `APPS_APRS_CTRL_HOST`. Una comprobación
de red **sin emitir ningún mensaje por APRS-IS ni radio** utiliza el comando UDP
`aprs_status`, documentado en
[OPTIONAL_APPS_DOCKER.md](docs/OPTIONAL_APPS_DOCKER.md).

Para verificar el resultado de envíos reales, consulte la auditoría del
ControlPanel: `meshcore: sent` y `aprsis: sent` confirman los resultados
registrados por los respectivos transportes. Eso no sustituye la comprobación
externa de aparición en [aprs.fi](https://aprs.fi/). Los errores históricos
`PARCIAL` o `ERROR` no se reescriben al reparar la conexión.

**Si Git detecta modificaciones locales**, no ejecute `git reset --hard`,
`git clean` ni restaure el archivo de Compose indiscriminadamente: compare
primero los cambios, guárdelos individualmente y sincronice solo los archivos
necesarios. Nunca borre `bot_data` ni copie el `.env` a un worktree público.

## ControlPanel

ControlPanel sigue siendo un servicio del host:

```bash
systemctl status meshnet-control-panel.service --no-pager
curl -fsS http://127.0.0.1:8790/health && echo
```

Cuando `COMPOSE_PROFILES` contiene `farmacias` y/o `emergencias`, el panel usa las acciones Docker correspondientes. En instalaciones legacy sin esos perfiles conserva las acciones systemd.

La agrupación DGT DATEX II se gestiona desde **Emergencias → Agrupación DGT**. Consulte [activación, persistencia y estadísticas](tools/ControlPanel/README.md#agrupación-dgt-datex-ii--emerg-dgt-11).

Acceso LAN habitual:

```text
http://IP_DE_LA_RASPBERRY:8790
```

## Migración desde systemd legacy

Antes de activar Farmacias/Emergencias Docker:

```bash
sudo systemctl disable --now \
  meshnet-farmacias-api.service \
  meshnet-farmacias-check.timer \
  meshnet-farmacias-daily.timer \
  meshnet-emergencias-api.service \
  meshnet-emergencias-check.timer
```

Comprobar:

```bash
systemctl is-active meshnet-farmacias-api.service
systemctl is-active meshnet-farmacias-check.timer
systemctl is-active meshnet-farmacias-daily.timer
systemctl is-active meshnet-emergencias-api.service
systemctl is-active meshnet-emergencias-check.timer
```

Todos deben quedar `inactive` cuando se utilizan sus equivalentes Docker.

## MeshCore y compatibilidad Python

Las imágenes principales continúan sobre Python 3.11. La dependencia MeshCore está limitada a la familia validada:

```text
meshcore>=2.2.28,<2.3.0
```

El Dockerfile ejecuta un smoke test de importación durante el build. Una versión futura incompatible debe hacer fallar CI/GHCR antes de llegar a producción.

## BBS con `meshcore_only`

BBS es opcional y compatible con el perfil MeshCore-only:

```env
RADIO_PROFILE=meshcore_only
BBS_ENABLED=1
```

La activación de BBS no obliga a habilitar Meshtastic.

## Diagnóstico rápido

```bash
docker compose -f docker-compose.rpi.yml ps
docker logs --tail 100 meshnet-broker
docker logs --tail 100 meshnet-bot
docker logs --tail 100 meshnet-aprs
docker logs --tail 100 meshnet-farmacias
docker logs --tail 100 meshnet-emergencias
journalctl -u meshnet-control-panel.service -n 100 --no-pager
```

Si `bot` o `aprs` muestran errores de conexión a `127.0.0.1:8765`, revise primero `meshnet-broker`: ambos dependen de él.

## Seguridad

- Nunca subir `.env`, tokens, contraseñas, claves API o passcodes.
- Limitar los puertos LAN mediante firewall cuando corresponda.
- No mantener simultáneamente schedulers Docker y timers systemd equivalentes.
- No utilizar `docker compose down -v` salvo que se pretenda eliminar datos.
- Respetar normativa de radioaficionado, APRS y las políticas de las fuentes externas.

## Pruebas

```bash
python3 -m compileall -q source shared tools
python3 -m pytest -q
```

## Licencia

Consulte [LICENSE](LICENSE).

## Gobernanza y continuidad del desarrollo

Para actuaciones de ingeniería, consultar [AGENTS.md](AGENTS.md), [instrucciones maestras](INSTRUCCIONES_MAESTRAS.md), [hoja técnica](docs/HOJA_RUTA_TECNICA.md) y [ROADMAP](docs/governance/ROADMAP.md). Estas referencias complementan la guía operativa y no sustituyen el historial ni la precedencia documental vigente. Las pruebas requieren aislamiento conforme a [TESTING](docs/governance/TESTING.md); no ejecutar pruebas con transportes reales.
