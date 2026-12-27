# Conexión MeshCore: TCP y Serial

Este documento describe únicamente el transporte entre MeshNet-Bot y un nodo
MeshCore Companion. No cambia `RADIO_PROFILE`, los mapas de canales, la BBS ni
las pasarelas existentes.

## Variables que mandan

La selección del transporte MeshCore se realiza con `MESHCORE_MODE`.

- `MESHCORE_MODE=tcp`: conexión al Companion MeshCore por IP.
- `MESHCORE_MODE=serial`: conexión directa a un Serial Companion mediante un
  dispositivo Linux como `/dev/ttyUSB0` o `/dev/ttyACM0`.

`MESH_TRANSPORT` pertenece al transporte Meshtastic histórico y no sustituye
`MESHCORE_MODE`. En perfiles que incluyen ambas radios pueden existir las dos
variables simultáneamente.

## Modo TCP

Configuración mínima:

```dotenv
MESHCORE_ENABLE=1
MESHCORE_MODE=tcp
MESHCORE_TCP_HOST=192.168.1.21
MESHCORE_TCP_PORT=5000
```

En este modo `MESHCORE_SERIAL_PORT` y `MESHCORE_SERIAL_BAUD` no intervienen.
Pueden quedar comentadas o conservar valores anteriores sin que el cliente TCP
las utilice.

El firmware del nodo debe ofrecer una interfaz Companion accesible mediante el
servidor TCP configurado en el propio dispositivo o en el transporte utilizado
por ese nodo.

## Modo Serial

Configuración mínima:

```dotenv
MESHCORE_ENABLE=1
MESHCORE_MODE=serial
MESHCORE_SERIAL_PORT=/dev/ttyUSB0
MESHCORE_SERIAL_BAUD=115200
```

El puerto debe obtenerse del host donde se ejecuta Docker:

```bash
ls -l /dev/ttyACM* /dev/ttyUSB* 2>/dev/null
```

No debe suponerse que siempre será `/dev/ttyACM0`. Adaptadores USB-UART suelen
aparecer como `/dev/ttyUSB0`; dispositivos con USB CDC pueden aparecer como
`/dev/ttyACM0`.

`docker-compose.rpi.yml` mantiene el broker con acceso privilegiado a los
dispositivos del host y no fija un nombre concreto de TTY. La selección se hace
exclusivamente mediante `MESHCORE_SERIAL_PORT`.

### Requisito de firmware

Abrir correctamente `/dev/ttyUSB0` o `/dev/ttyACM0` no demuestra que el nodo sea
un Serial Companion. El firmware debe estar compilado/flasheado como MeshCore
Serial Companion y responder al `APP_START` que envía `meshcore_py`.

Una secuencia como esta:

```text
Serial Connection started
Connected successfully: /dev/ttyUSB0
Sending appstart command
No response from meshcore node, disconnecting
Are you sure your node is a serial companion ?
```

significa que el transporte serie físico funciona pero el firmware no completa
el protocolo Companion.

## Perfiles de radio

El transporte MeshCore es independiente del perfil. Los mismos bloques TCP o
Serial pueden utilizarse cuando el perfil habilita MeshCore:

```dotenv
RADIO_PROFILE=meshcore_only
```

```dotenv
RADIO_PROFILE=meshtastic_a_meshcore_embedded_b
```

```dotenv
RADIO_PROFILE=meshcore_a_meshtastic_embedded_b
```

El perfil decide qué radios existen y cuál es la salida predeterminada. La
variable `MESHCORE_MODE` decide únicamente cómo se alcanza el Companion
MeshCore.

## Cambio de TCP a Serial

Partiendo de una configuración TCP que funciona:

```dotenv
MESHCORE_MODE=tcp
MESHCORE_TCP_HOST=192.168.1.21
MESHCORE_TCP_PORT=5000
```

cambiar a:

```dotenv
MESHCORE_MODE=serial
MESHCORE_SERIAL_PORT=/dev/ttyUSB0
MESHCORE_SERIAL_BAUD=115200
```

No es necesario eliminar `MESHCORE_TCP_HOST` ni `MESHCORE_TCP_PORT`; quedan
inactivos mientras `MESHCORE_MODE=serial`.

## Cambio de Serial a TCP

Partiendo de:

```dotenv
MESHCORE_MODE=serial
MESHCORE_SERIAL_PORT=/dev/ttyUSB0
MESHCORE_SERIAL_BAUD=115200
```

cambiar a:

```dotenv
MESHCORE_MODE=tcp
MESHCORE_TCP_HOST=192.168.1.21
MESHCORE_TCP_PORT=5000
```

Los valores serial pueden conservarse para un cambio posterior; no se utilizan
en modo TCP.

## Comprobaciones operativas

Variables efectivas del broker:

```bash
docker exec meshnet-broker env | grep -E 'MESHCORE_MODE|MESHCORE_TCP|MESHCORE_SERIAL'
```

Dispositivos serie visibles en el host:

```bash
ls -l /dev/ttyACM* /dev/ttyUSB* 2>/dev/null
```

Dispositivos visibles dentro del broker:

```bash
docker exec meshnet-broker sh -c 'ls -l /dev/ttyACM* /dev/ttyUSB* 2>/dev/null || true'
```

En TCP no es necesario que exista ningún dispositivo TTY. En Serial deben
coincidir `MESHCORE_SERIAL_PORT`, el dispositivo visible en el host y el visible
en el contenedor.

## Configuración recomendada para un `.env` reutilizable

Se pueden conservar ambas configuraciones y cambiar solo `MESHCORE_MODE`:

```dotenv
MESHCORE_ENABLE=1

# Selección activa: tcp | serial
MESHCORE_MODE=tcp

# Parámetros TCP
MESHCORE_TCP_HOST=192.168.1.21
MESHCORE_TCP_PORT=5000

# Parámetros Serial
MESHCORE_SERIAL_PORT=/dev/ttyUSB0
MESHCORE_SERIAL_BAUD=115200
```

El código selecciona exclusivamente el bloque correspondiente al valor de
`MESHCORE_MODE`. Esto evita tener que reescribir el `.env` al alternar entre un
nodo de red y un nodo conectado físicamente al host.

## Anuncio manual del nodo desde Telegram

El comando `/mc_advert` anuncia exclusivamente la identidad del Companion que
ya utiliza el Broker. Usa `meshcore==2.3.17` y la API nativa
`commands.send_advert(flood=False/True)`, sin una segunda conexión a la radio.

- `/mc_advert`: menú Zero Hop (local) o Flood (propagado por repetidores).
- `/mc_advert local` y `/mc_advert flood`: abren una confirmación, no transmiten por sí solos.
- `/mc_advert estado`: último resultado y tiempos de espera, sin transmisión.
- `/mc_advert ayuda`: sintaxis.

Solo administradores incluidos en ADMIN_IDS, en chat privado. La confirmación
caduca a los 60 segundos, es de un solo uso y permite cancelar. El Broker limita
a una solicitud cada 60 segundos y a un Flood cada 300 segundos, como mínimo;
mantiene también una sola solicitud en curso. Los límites y el estado son
volátiles, se reinician al reiniciar el proceso. No se programan anuncios,
no se reintentan y no se cambia la política de ubicación del dispositivo.
El anuncio puede incluir información pública de identidad y posición según
esa política. Una aceptación de la orden no demuestra la recepción RF.

Contrato aditivo de control TCP: `{"cmd":"MESHCORE_ADVERT","params":{"mode":"local"}}`
(modos exactos `local`, `flood`, `status`). Se admite únicamente el peer
`127.0.0.1` dentro del namespace del Broker; el Bot debe usar ese host de
control (valor habitual en Docker compartido). El control local confía en los
procesos del mismo namespace; la autorización por ADMIN_IDS se aplica en
Telegram y no constituye autenticación criptográfica del socket. No se amplía
el acceso remoto ni se altera la política de los comandos ya existentes.
El resultado de escritura es `ok=true, accepted=true, mode` únicamente ante
EventType.OK; un timeout o excepción se informa como resultado incierto.
Errores: invalid_mode, advert_local_only, meshcore_disabled,
meshcore_not_connected, advert_unavailable, advert_busy, advert_cooldown
(con retry_after), advert_rejected y advert_unknown. El estado incluye
last_mode, last_result, inflight y los tiempos de espera por modo, en segundos.

No altera canales, mensajes, contactos, rutas, ACK, colas, Farmacias,
Emergencias, APRS, configuración, dependencias ni firmware. Para revertir,
revertir el commit de esta extensión y reconstruir Bot y Broker coordinadamente.
