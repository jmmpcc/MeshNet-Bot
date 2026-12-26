# Integración y compatibilidad

| Sistema | Contrato a preservar | Estado de compatibilidad |
|---|---|---|
| WebAdmin / ControlPanel | Rutas, permisos, manifiestos, configuración y acciones | Código local existente; contrato externo no certificado |
| MeshNet-Mobile | API REST v1, capabilities, autenticación y sesiones; entrypoint estable | Entrypoint v7058 observado; cliente externo no verificado |
| MiniBroker | Contratos de control, colas, routing y ACK aplicables | Versión externa pendiente de inventario |
| Firmwares MeshCore / Meshtastic | Protocolo, canales, límites y perfiles | Matriz física pendiente; no inferir compatibilidad |
| APRS | RF/IS, filtros, formato y deduplicación | Validación CI parcial; fallo workflow pendiente |

Referencias: [Mobile API](../../tools/MobileAPI/README.md), [ControlPanel](../../tools/ControlPanel/README.md), [Broker](../BROKER_README.md), [MeshCore](../MESHCORE_CONNECTION.md), [APRS](../APRS_GATEWAY.md).

Cada cambio de API debe identificar repositorio, versión, commit, consumidores, permisos, entradas/salidas, estados, errores, migración, compatibilidad hacia atrás y reversión. No retirar Bearer histórico ni cambiar entrypoint sin validar consumidores. No modificar repositorios externos sin autorización. Mantener prompts de producto separados de instrucciones de agentes.

Para incorporar GOV en otra IA: leer AGENTS, instrucciones maestras, hoja técnica, ROADMAP y evidencia; contrastar Git; continuar sólo el bloque autorizado. No usar memoria conversacional como autoridad de estado.
