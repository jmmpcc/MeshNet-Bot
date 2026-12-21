"""Entrega agrupada optativa DGT, separada de los boletines de emergencia.

Reutiliza el planificador B, el broker y la persistencia histórica. Los grupos
que no pueden representarse sin perder información quedan en la cola original.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime
import hashlib
import json
import time

from .datex_formatters import (
    format_datex_group,
    build_datex_aprs_event,
)
from .emergency_dispatcher import (
    dispatch_secondary_outputs,
    secondary_outputs_allowed,
)
from .datex_grouping import notification_group_key, consolidate_authorized_group
from .datex_incremental import TERMINAL, plan_datex_changes, acknowledge_datex_change, retry_datex_change
from .models import Event


def _authorized(event: Event, route: str, config: dict, now: datetime,
                terminal: bool = False) -> bool:
    """Revalida una medida original, sin alterar su categoría ni severidad."""
    from .engine import event_matches
    from .notifier import route_event, is_current, _route_is_configured

    if not event_matches(event, config) or not _route_is_configured(config, route):
        return False
    if terminal:
        if event.status not in TERMINAL:
            return False
        event = Event.from_dict(event.to_dict())
        event.status = "active"
        event.started_at = event.expected_end = ""
    return is_current(event, now) and route_event(event, config) == route


def prepare_datex_delivery(root: dict, legacy: dict, events: list[Event],
                           config: dict, now: datetime, source_ok: bool) -> set[str]:
    """Planifica solamente grupos representables y devuelve IDs reservados.

    Emergencias conserva el dispatcher individual (incluye RF, IS y voz).
    Todas las medidas meteo/servicios deben caber para cualquiera de las tres
    acciones; de otro modo se mantiene el recorrido histórico íntegro.
    """
    from .notifier import route_event

    previous = root.get("datex_grouping_active", {})
    old_ids = set(previous.get("managed_ids", {}))
    old_ids.update(i for group in previous.get("observed", {}).values()
                   for i in group["event_ids"])
    if not source_ok:
        # Una recogida fallida no permite despachar ni migrar datos agrupados.
        return old_ids | {p["event_id"] for p in legacy["pending"]
                          if p["event"].get("source") == "dgt_datex"}
    groups = defaultdict(list)
    terminal = []
    limit = min(140, int(config["notifications"].get("max_bytes", 140)))
    for event in events:
        if event.source != "dgt_datex":
            continue
        if event.status in TERMINAL:
            if event.event_id in old_ids:
                terminal.append(event)
            continue
        route = route_event(event, config)
        if route not in {"meteo", "servicios"} or not _authorized(event, route, config, now):
            continue
        try:
            key = notification_group_key(event, route)
            if key.startswith("dgt_group:"):
                groups[(key, route)].append(event)
        except (ValueError, TypeError, KeyError, OverflowError):
            continue
    chosen = []
    selected_keys = set()
    for (key, route), members in sorted(groups.items()):
        try:
            if all(format_datex_group(members, route, action, limit)
                   for action in ("new", "updated", "resolved")):
                chosen.extend(members)
                selected_keys.add(key)
        except (ValueError, TypeError, KeyError, OverflowError):
            continue
    # Si un grupo aún vigente deja de ser representable, devolverlo a legacy;
    # no deducir una finalización de la simple exclusión del nuevo formato.
    fallback_keys = {key for key, route in groups if key not in selected_keys}
    if fallback_keys and previous:
        from copy import deepcopy
        previous = deepcopy(previous)
        for key in fallback_keys:
            for field in ("observed", "delivered", "pending", "suspended"):
                previous.get(field, {}).pop(key, None)
        # Si una medida antes agrupada pasa a ser desconocida, preservar su
        # aviso individual aunque el raw_hash histórico no incluya ese campo.
        from .notifier import _enqueue_pending
        for (key, route), members in groups.items():
            if key not in fallback_keys or key not in root.get("datex_grouping_active", {}).get("observed", {}):
                continue
            for event in members:
                if not any(p["event_id"] == event.event_id for p in legacy["pending"]):
                    change = "updated" if event.event_id in legacy["delivered"] else "new"
                    _enqueue_pending(legacy["pending"], event, route, change, now.timestamp(), config)
    chosen_ids = {e.event_id for e in chosen}
    # Si cambia el ámbito o ruta de una medida gestionada y ya no es
    # agrupable, devolver su pendiente al recorrido original.
    from .notifier import _enqueue_pending
    for event in events:
        if event.event_id not in old_ids or event.event_id in chosen_ids or event.status in TERMINAL:
            continue
        route = route_event(event, config)
        if route and _authorized(event, route, config, now) and not any(
            p["event_id"] == event.event_id for p in legacy["pending"]
        ):
            old_key = previous.get("managed_ids", {}).get(event.event_id)
            if old_key in previous.get("pending", {}) or old_key in previous.get("suspended", {}):
                _enqueue_pending(legacy["pending"], event, route,
                                 "updated" if event.event_id in legacy["delivered"] else "new",
                                 now.timestamp(), config)
    state, _ = plan_datex_changes(previous, legacy, chosen + terminal, config,
                                  now, source_ok=True)
    root["datex_grouping_active"] = state
    reserved = {e.event_id for e in chosen}
    managed = {i: k for i, k in previous.get("managed_ids", {}).items()
               if k not in fallback_keys}
    for key, snapshot in state["observed"].items():
        if key in selected_keys:
            managed.update({i: key for i in snapshot["event_ids"]})
    state["managed_ids"] = managed
    # Cierres parciales sólo anuncian el conjunto restante, no un cierre total.
    for event in terminal:
        key = managed.get(event.event_id)
        if key and (key in selected_keys or key in state["pending"]):
            reserved.add(event.event_id)
    return reserved


def deliver_datex_groups(root: dict, legacy: dict, events: list[Event],
                         config: dict, now: datetime, source_ok: bool,
                         persist) -> dict:
    """Envía grupos debidos a destinos actuales y persiste cada ACK.

    persist() guarda el estado raíz, antes y después de cada aceptación.
    Una aceptación del broker no prueba recepción por radio. Una pérdida
    del ACK puede causar reintento, igual que en el protocolo original.
    """
    from .notifier import target_for, _send_message, _event_snapshot, _audit_mesh_delivery
    from shared.delivery_audit import new_operation_id

    report = {"sent": 0, "failed": 0, "frames": 0}
    state = root.get("datex_grouping_active")
    if not state or not source_ok or not config["notifications"].get("enabled"):
        return report
    if not config.get("sources", {}).get("dgt_datex", {}).get("enabled"):
        return report
    by_id = {e.event_id: e for e in events}
    max_groups = max(1, int(config["notifications"].get("max_events_per_broadcast", 3)))
    delay = max(0.0, float(config["notifications"].get("inter_message_delay_seconds", 8)))
    count = defaultdict(int)
    for key, item in sorted(state["pending"].items(), key=lambda pair: pair[1]["created_at"]):
        snapshot = item["snapshot"]
        route, change = snapshot["route"], item["change"]
        if route not in {"meteo", "servicios"} or count[route, change] >= max_groups:
            continue
        if item["not_before"] > now.timestamp():
            continue
        members = [by_id.get(i) for i in snapshot["event_ids"]]
        terminal = change == "resolved"
        if not members or not all(e is not None and _authorized(e, route, config, now, terminal)
                                  and notification_group_key(e, route) == key for e in members):
            continue
        # Ante cambios de datos entre planificación y envío, no usar el
        # snapshot viejo. Para FIN se comprueban los terminales originales.
        if not terminal and consolidate_authorized_group(route, members)["semantic_hash"] != snapshot["semantic_hash"]:
            continue
        message = format_datex_group(members, route, change,
                                     min(140, int(config["notifications"].get("max_bytes", 140))))
        if not message:
            continue
        targets = target_for(config, route)
        targets = targets.get("targets") or [targets]
        count[route, change] += 1
        # La identidad incluye destino y contenido; cambiar canal o contenido
        # nunca reutiliza una aceptación correspondiente a otra transmisión.
        receipts = item.setdefault("accepted", [])
        operation = item.setdefault("operation_id", new_operation_id("emergencias"))
        persist()
        failed = False
        for target in targets:
            token = hashlib.sha256(json.dumps([target, message], sort_keys=True).encode()).hexdigest()
            if token in receipts:
                continue
            try:
                response = _send_message(config, target, message)
            except Exception:
                response = {"ok": False, "reason": "request_failed"}
            # Vincular todos los registros a la misma operación física, sin
            # representar cada medida como una transmisión distinta.
            if response.get("ok"):
                receipts.append(token)
                persist()
                report["frames"] += 1
            _audit_mesh_delivery(operation_id=operation, event=None, target=target,
                                 message=message, response=response, route=route, change=change,
                                 group=snapshot)
            if not response.get("ok"):
                failed = True
                break
            if delay:
                time.sleep(delay)
        if failed:
            retry_datex_change(state, key, snapshot["semantic_hash"], change, config, now)
            report["failed"] += 1
            persist()
            continue
        if acknowledge_datex_change(state, key, snapshot["semantic_hash"], change):
            member_ids = set(snapshot["event_ids"])
            # Las bajas parciales de esta misma agrupación ya quedan reflejadas
            # en la actualización; no emitir después sus FIN individuales.
            member_ids.update(i for i, owner in state.get("managed_ids", {}).items()
                              if owner == key and i in by_id and by_id[i].status in TERMINAL)
            legacy["pending"][:] = [p for p in legacy["pending"] if p["event_id"] not in member_ids]
            for event in members:
                legacy["delivered"][event.event_id] = {
                    **_event_snapshot(event, route), "sent_at": now.isoformat(), "change": change,
                }
            for event_id in member_ids - set(snapshot["event_ids"]):
                event = by_id[event_id]
                legacy["delivered"][event_id] = {
                    **_event_snapshot(event, route), "sent_at": now.isoformat(), "change": "resolved",
                }
            if terminal:
                state["managed_ids"] = {i: owner for i, owner in state.get("managed_ids", {}).items()
                                        if owner != key}
            report["sent"] += 1
            persist()

            # Una sola operación secundaria por grupo.
            # Las autorizaciones APRS son independientes
            # y la voz RF conserva su ámbito histórico.
            if secondary_outputs_allowed(route, members[0], config=config):
                try:
                    aprs_event = build_datex_aprs_event(
                        members,
                        route,
                        change,
                    )

                    secondary = dispatch_secondary_outputs(
                        aprs_event,
                        message,
                        operation_id=operation,
                        route=route, config=config,
                    )

                    for transport in (
                        "aprs_rf",
                        "aprsis_bulletin",
                    ):
                        response = secondary.get(
                            transport, {}
                        )

                        if not response.get("ok", True):
                            print(
                                "[emergencias] DATEX "
                                f"{transport} WARN "
                                f"group={key}: "
                                f"{response.get('reason', 'error')}",
                                flush=True,
                            )

                except Exception as exc:
                    # La entrega Mesh ya está confirmada.
                    # No provocar retransmisiones por APRS.
                    print(
                        "[emergencias] DATEX APRS WARN "
                        f"group={key}: "
                        f"{type(exc).__name__}",
                        flush=True,
                    )

    return report


def remove_redundant_datex_pending(root: dict, legacy: dict, reserved: set[str],
                                  now: datetime) -> None:
    """Retira pendientes individuales cubiertos por una entrega semántica previa.

    Los todavía no confirmados se conservan para permitir revertir al recorrido
    histórico. No se convierte una observación inicial en una entrega.
    """
    from .notifier import _event_snapshot

    state = root.get("datex_grouping_active", {})
    covered = set()
    for key, group in state.get("observed", {}).items():
        if key in state["pending"]:
            continue
        confirmation = state["delivered"].get(key)
        if confirmation and confirmation["semantic_hash"] == group["semantic_hash"]:
            for event_id, payload in group["members"].items():
                if event_id in reserved:
                    covered.add(event_id)
                    event = Event.from_dict(payload)
                    observed = _event_snapshot(event, group["route"])
                    existing = legacy["delivered"].get(event_id, {})
                    if any(existing.get(k) != v for k, v in observed.items()):
                        legacy["delivered"][event_id] = {
                            **observed, "sent_at": now.isoformat(), "change": "updated",
                        }
    legacy["pending"][:] = [p for p in legacy["pending"] if p["event_id"] not in covered]


def revalidate_datex_pending(legacy: dict, events: list[Event], config: dict,
                            now: datetime) -> None:
    """Retira pendientes DGT que ya no están autorizados según la instantánea.

    No modifica los elementos de otras fuentes. Se llama sólo tras una
    recogida DGT correcta y con la agrupación expresamente habilitada.
    """
    by_id = {e.event_id: e for e in events}
    kept = []
    for item in legacy["pending"]:
        if item["event"].get("source") != "dgt_datex":
            kept.append(item)
            continue
        event = by_id.get(item["event_id"])
        if event is not None and _authorized(event, item["route"], config, now,
                                             item["change"] == "resolved"):
            item["event"] = event.to_dict()
            kept.append(item)
    legacy["pending"][:] = kept


def restore_individual_pending(root: dict, legacy: dict, events: list[Event],
                               config: dict, now: datetime) -> None:
    """Revierte pendientes agrupados al notificador anterior.

    Conserva pendientes exclusivamente semánticos (por ejemplo un cambio de
    velocidad que no modifica raw_hash). No retransmite grupos ya completos.
    Una reversión durante una entrega parcial puede repetir un destino: no
    existe una correspondencia 1:1 entre el mensaje agrupado y los individuales.
    """
    from .notifier import _enqueue_pending

    grouped = root.get("datex_grouping_active", {})
    by_id = {e.event_id: e for e in events}
    for item in grouped.get("pending", {}).values():
        route, change = item["snapshot"]["route"], item["change"]
        for event_id in item["snapshot"]["event_ids"]:
            event = by_id.get(event_id)
            if event is not None and _authorized(event, route, config, now, change == "resolved"):
                _enqueue_pending(legacy["pending"], event, route, change, now.timestamp(), config)
    root.pop("datex_grouping_active", None)
