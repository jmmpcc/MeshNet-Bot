# Pruebas y aceptación

## Gate de seguridad previo

No ejecutar pruebas hasta demostrar aislamiento de producción: directorios temporales, configuración sintética, credenciales ficticias, sin dispositivos serie/USB ni sockets de producción, sin acceso a Docker del host ni systemd, y red externa bloqueada. Sustituir transportes RF, APRS-IS, mesh, Telegram, SMTP/IMAP y fuentes externas por dobles de prueba. Si no puede demostrarse el aislamiento: BLOCKED. No lanzar workflows que publiquen imágenes o escriban en Git.

## Matriz mínima según alcance

| Área | Cobertura requerida |
|---|---|
| Broker / mesh | Routing, canales, ACK, duplicados, límites, colas, reconexión |
| APRS | RF/IS independientes, filtros, formato, deduplicación, entrega secundaria simulada |
| DGT / Farmacias | Fixtures, agrupación, geografía, categorías, estados terminales, scheduler sin emisiones |
| ControlPanel | Configuración, permisos, persistencia, acciones permitidas, errores |
| API | Contratos, autenticación, permisos, compatibilidad y respuestas de error |
| Docker | Validación compose con entorno sintético, sin arrancar servicios |
| GOV-01 | Referencias, UTF-8, un salto EOF, diff exclusivamente documental, seguridad |

Comandos candidatos a verificar en el commit real: `python3 -m pytest`, `python3 -m unittest`, `python3 -m compileall`, `docker compose config --quiet`. No ejecutarlos indiscriminadamente; revisar primero imports, fixtures, plugins y efectos laterales. El workflow histórico de importación ControlPanel contiene operaciones de escritura y no es una prueba segura ordinaria.

Registrar entorno, versiones, HEAD, comando, aislamiento, casos y resultado PASS/FAIL/SKIP/BLOCKED/NOT RUN. Separar compilación, simulación, integración, instalación, validación física y producción. Una simulación no sustituye un gate físico obligatorio. Rollout y rollback en Pi requieren autorización separada.

## Regresion especifica FARMA-02K

La cobertura incluye:

- Normalizacion de comandos y menciones.
- Canal autorizado y mensajes directos.
- Contactos conocidos y desconocidos.
- Recuperacion de claves desde indices SDK.
- Alias ambiguos y colisiones.
- Prefijos equivalentes con identidad completa.
- Rechazo de claves contradictorias.
- Limites, duplicados y respuestas fragmentadas.
- Regresiones MeshCore, Emergencias, Zaragoza,
  Enviar, BBS y scope automatico de transmision.

Resultado reportado: 149/149 PASS.

No acredita autenticacion criptografica mediante
alias, ni funcionamiento fisico del nodo nuevo.

La prohibicion de emisiones reales durante pruebas
se mantiene para todos los transportes.
