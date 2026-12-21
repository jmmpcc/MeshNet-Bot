"""Planificador persistente DGT en sombra: nunca transmite ni altera la cola histórica.

Las agrupaciones sólo se crean tras aplicar los filtros existentes. El adaptador
de entrega futuro debe confirmar expresamente el resultado de cada agrupación.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime
from typing import Any

from .datex_grouping import consolidate_authorized_group, notification_group_key
from .models import Event

TERMINAL = {"resolved", "cancelled", "expired"}
SCHEMA = 1


def plan_datex_changes(
    previous: dict[str, Any],
    legacy: dict[str, Any],
    events: list[Event],
    config: dict[str, Any],
    now: datetime,
    *,
    source_ok: bool,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Calcula el próximo estado de simulación sin modificar los argumentos.

    previous es el estado agrupado persistido; legacy es la cola individual
    anterior a esta comprobación. events contiene la instantánea del motor.
    source_ok exige una recogida DGT válida. No se deduce un cierre por ausencia,
    caducidad, modificación territorial o cambio de matriz.
    """
    from .engine import event_matches
    from .notifier import route_event, is_current, _route_is_configured

    state = deepcopy(previous) if previous else {
        "schema": SCHEMA, "initialized": False, "observed": {},
        "delivered": {}, "pending": {},
    }
    if state.get("schema") != SCHEMA:
        raise ValueError("Versión de estado agrupado DGT desconocida")
    observed, delivered, pending = (
        state["observed"], state["delivered"], state["pending"]
    )
    report = {"mode": "shadow", "groups": 0, "queued": {
        "new": 0, "updated": 0, "resolved": 0,
    }, "fallback": 0, "pending": len(pending), "due": 0}
    notifications = config["notifications"]
    enabled = notifications.get("enabled", False)
    source_enabled = config.get("sources", {}).get("dgt_datex", {}).get("enabled", False)
    if not enabled or not source_enabled:
        pending.clear()
        # Al reactivar, tomar una referencia nueva sin reproducir el pasado.
        state.update(initialized=False, observed={}, delivered={}, suspended={}, rebaseline=True)
        report.update(pending=0, paused="disabled")
        return state, report
    if not source_ok:
        report["paused"] = "source_unavailable"
        return state, report

    by_id = {event.event_id: event for event in events if event.source == "dgt_datex"}
    groups: dict[str, tuple[str, list[Event]]] = {}
    for event in by_id.values():
        if not event_matches(event, config) or not is_current(event, now):
            continue
        route = route_event(event, config)
        if not route or not _route_is_configured(config, route):
            continue
        try:
            key = notification_group_key(event, route)
            if not key.startswith("dgt_group:"):
                report["fallback"] += 1
                continue
            groups.setdefault(key, (route, []))[1].append(event)
        except (ValueError, TypeError, OverflowError):
            # Datos no serializables: el notificador individual sigue intacto.
            report["fallback"] += 1

    current = {}
    for key, (route, members) in sorted(groups.items()):
        try:
            snapshot = consolidate_authorized_group(route, members)
        except (ValueError, TypeError, OverflowError):
            report["fallback"] += len(members)
            continue
        snapshot["members"] = {
            event.event_id: event.to_dict() for event in members
        }
        current[key] = snapshot
    report["groups"] = len(current)

    def authorized_terminal(event: Event, route: str) -> bool:
        """Revalida una finalización con las reglas vigentes, sin falsear el evento."""
        if event.status not in TERMINAL or not event_matches(event, config):
            return False
        active = Event.from_dict(event.to_dict())
        active.status = "active"
        active.started_at = active.expected_end = ""
        return route_event(active, config) == route and _route_is_configured(config, route)

    def enqueue(key: str, snapshot: dict, change: str) -> None:
        """Actualiza el spool conservando ventana y reintentos de la misma acción."""
        existing = pending.get(key)
        if existing and existing["change"] == "new" and change != "resolved":
            change = "new"
        clock = now.timestamp()
        window = float(notifications["incremental"].get("batch_window_seconds", {})
                       .get(snapshot["route"], 300))
        pending[key] = {
            "snapshot": deepcopy(snapshot), "change": change,
            "created_at": existing["created_at"] if existing else clock,
            "not_before": existing["not_before"] if existing else clock + window,
            "attempts": existing["attempts"] if existing else 0,
        }
        report["queued"][change] += 1

    if not state["initialized"]:
        # Migración conservadora: no considerar entregado un grupo sólo porque
        # uno de sus miembros consta en el histórico de entregas.
        old_observed = legacy.get("observed", {})
        old_delivered = legacy.get("delivered", {})
        old_pending = {item.get("event_id") for item in legacy.get("pending", [])}
        for key, snapshot in current.items():
            members = snapshot["members"]
            def matches(record, event):
                return (record.get("raw_hash") == event["raw_hash"]
                        and record.get("route") == snapshot["route"]
                        and record.get("status") == event["status"])
            all_delivered = all(matches(old_delivered.get(i, {}), e)
                                for i, e in members.items())
            all_observed = all(matches(old_observed.get(i, {}), e)
                               for i, e in members.items())
            if legacy.get("initialized") and not state.get("rebaseline"):
                if all_delivered and not old_pending.intersection(members):
                    delivered[key] = deepcopy(snapshot)
                if old_pending.intersection(members) or not all_observed:
                    enqueue(key, snapshot, "updated" if all_delivered else "new")
            observed[key] = deepcopy(snapshot)
        state["initialized"] = True
        state.pop("rebaseline", None)
    else:
        for key, snapshot in current.items():
            old = observed.get(key)
            queued = pending.get(key)
            suspended = state.get("suspended", {}).pop(key, None)
            if queued is None and suspended and suspended["snapshot"]["semantic_hash"] == snapshot["semantic_hash"]:
                pending[key] = suspended
                queued = suspended
            # Si cambia un ID o una versión, refrescar trazabilidad del pendiente
            # sin reiniciar su vencimiento; la huella no cambia por ello.
            if old is None or old["semantic_hash"] != snapshot["semantic_hash"]:
                confirmed = delivered.get(key)
                if confirmed and confirmed["semantic_hash"] == snapshot["semantic_hash"]:
                    pending.pop(key, None)
                else:
                    enqueue(key, snapshot, "updated" if confirmed else "new")
            elif queued:
                if queued["change"] == "resolved":
                    pending.pop(key, None)
                else:
                    queued["snapshot"] = deepcopy(snapshot)
            observed[key] = deepcopy(snapshot)
        for key in set(observed) - set(current):
            old = observed[key]
            route = old["route"]
            members = old["event_ids"]
            terminal = [by_id.get(i) for i in members]
            confirmed_terminal = bool(terminal) and all(
                event is not None and authorized_terminal(event, route)
                for event in terminal
            )
            if confirmed_terminal and key in delivered:
                if pending.get(key, {}).get("change") != "resolved":
                    enqueue(key, old, "resolved")
                # Conservar las pruebas individuales de cierre para el futuro
                # formateador; no anunciar el cierre a partir de una ausencia.
                pending[key]["terminal_events"] = [event.to_dict() for event in terminal]
            else:
                abandoned = pending.pop(key, None)
                if abandoned and not confirmed_terminal and abandoned["change"] != "resolved":
                    state.setdefault("suspended", {})[key] = abandoned
                if confirmed_terminal:
                    state.get("suspended", {}).pop(key, None)
                # Retener la última observación: una exclusión territorial o
                # una instantánea incompleta no es una nueva incidencia.
                if confirmed_terminal:
                    observed.pop(key, None)

    state["last_check_at"] = now.isoformat()
    report["pending"] = len(pending)
    report["due"] = sum(item["not_before"] <= now.timestamp() for item in pending.values())
    return state, report


def acknowledge_datex_change(state: dict, key: str, semantic_hash: str, change: str) -> bool:
    """Confirma una entrega simulada exacta; rechaza resultados obsoletos.

    Uso exclusivo del adaptador de pruebas hasta integrar el envío consolidado.
    El estado se persiste posteriormente con el mecanismo atómico existente.
    """
    item = state["pending"].get(key)
    if not item or item["change"] != change or item["snapshot"]["semantic_hash"] != semantic_hash:
        return False
    if change == "resolved":
        state["delivered"].pop(key, None)
        state["observed"].pop(key, None)
    else:
        state["delivered"][key] = deepcopy(item["snapshot"])
    del state["pending"][key]
    return True


def retry_datex_change(state: dict, key: str, semantic_hash: str, change: str,
                       config: dict, now: datetime) -> bool:
    """Aplica el retroceso histórico a una entrega simulada que ha fallado."""
    item = state["pending"].get(key)
    if not item or item["change"] != change or item["snapshot"]["semantic_hash"] != semantic_hash:
        return False
    settings = config["notifications"]["incremental"]
    base = max(1, int(settings.get("retry_base_seconds", 60)))
    maximum = max(base, int(settings.get("retry_max_seconds", 3600)))
    item["attempts"] += 1
    item["not_before"] = now.timestamp() + min(maximum, base * 2 ** min(60, item["attempts"] - 1))
    return True
