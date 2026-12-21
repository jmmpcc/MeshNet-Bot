"""Persistencia independiente de la matriz APRS de Emergencias."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from tools.emergencias_guardia.emergencias.config import (
    atomic_write_json,
)

TRANSPORTS = ("aprsis", "aprs_rf")
FIELD = "secondary_transports"


def validate_matrix(value: dict) -> dict:
    """Valida las listas de categorias de ambos transportes."""

    if not isinstance(value, dict):
        raise ValueError("Invalid APRS matrix")

    if set(value) != set(TRANSPORTS):
        raise ValueError("Invalid APRS transports")

    result = {}

    for transport in TRANSPORTS:
        items = value[transport]

        if not isinstance(items, list):
            raise ValueError("Invalid category list")

        if not all(isinstance(item, str) for item in items):
            raise ValueError("Invalid category")

        result[transport] = sorted({
            item.strip().lower()
            for item in items if item.strip()
        })

    return result


def propagation_matrix(
    config_path: Path,
    updates: dict | None = None,
) -> dict:
    """
    Consulta o guarda notifications.secondary_transports.

    updates=None solo consulta.
    Las listas vacias representan desactivacion explicita.
    No modifica ninguna otra opcion ni el historial.
    """

    try:
        config = json.loads(
            config_path.read_text(encoding="utf-8")
        )
    except FileNotFoundError:
        if updates is not None:
            raise
        return {"configured": False, "matrix": {}}

    if not isinstance(config, dict):
        raise ValueError("Invalid configuration")

    notifications = config.get("notifications", {})

    if not isinstance(notifications, dict):
        raise ValueError("Invalid notifications")

    if updates is not None:
        matrix = validate_matrix(updates)

        if notifications.get(FIELD) != matrix:
            config.setdefault("notifications", {})[FIELD] = matrix
            atomic_write_json(config_path, config)

        return {"configured": True, "matrix": matrix}

    if FIELD not in notifications:
        return {"configured": False, "matrix": {}}

    return {
        "configured": True,
        "matrix": validate_matrix(notifications[FIELD]),
    }


def main() -> None:
    """Interfaz controlada para ejecucion dentro de Docker."""

    from tools.emergencias_guardia.emergencias.config import (
        CONFIG_FILE,
    )

    command = sys.argv[1]

    if command == "status":
        updates = None
    elif command == "set":
        updates = json.loads(sys.argv[2])
    else:
        raise ValueError("Invalid command")

    print(json.dumps(
        propagation_matrix(CONFIG_FILE, updates),
        ensure_ascii=False,
    ))


if __name__ == "__main__":
    main()
