# Arquitectura y contratos

Referencias operativas: [README](../../README.md), [OPERATIONS](../OPERATIONS.md), [Broker](../BROKER_README.md), [APRS](../APRS_GATEWAY.md), [MeshCore](../MESHCORE_CONNECTION.md), [Correo](../EMAIL_TO_MESH.md), [DATEX II](../EMERG_DGT_06.md).

Broker centraliza comunicaciones y control de rutas/colas. Bot, APRS, bridges, BBS, correo y aplicaciones auxiliares deben preservar sus contratos con el Broker. ControlPanel administra mediante manifiestos y operaciones permitidas; Mobile API conserva su punto de entrada estable y superficie de lectura. No asumir que una aceptación de cola equivale a recepción RF.

Farmacias y Emergencias tienen perfiles Docker opcionales y unidades legacy; nunca activar ambos mecanismos equivalentes. COMPOSE_PROFILES indica disponibilidad, no arranque; MESHNET_DOCKER_SERVICES selecciona servicios administrados. Preservar persistencia y permisos, migraciones conservadoras y arranque coordinado.

DATEX II conserva filtros geográficos, categorías, severidad, agrupación, estados terminales, deduplicación y entrega incremental. APRS es entrega secundaria sujeta a filtros Mesh, aceptación del Broker y matriz persistente por transporte; listas vacías bloquean el transporte correspondiente. No rebajar mínimos ni cambiar límites, ACK o fallback sin requisito aprobado.

Base observada: Python 3.11 en imagen principal; MeshCore 2.3.17 fijado; arquitecturas amd64, arm/v7 y arm64. Verificar manifiestos reales antes de cambiar dependencias. Véase [integración](README_INTEGRACION.md) para contratos externos y compatibilidad pendiente.
