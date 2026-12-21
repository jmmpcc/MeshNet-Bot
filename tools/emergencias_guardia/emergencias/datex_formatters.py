"""Formatos DGT consolidados conservadores, sin modificar los formatos históricos."""
from __future__ import annotations

import math

from .datex_grouping import _scope, notification_group_key
from .formatters import CATEGORY_LABELS, SEVERITY_LABELS, google_maps_url
from .models import Event
from .sources.datex2 import classify_datex_measure, _humanize, _title_for

# Sólo traducir medidas cuya semántica y condiciones conocemos. Cualquier otro
# código, condición dimensional o combinación vuelve al notificador individual.
_VEHICLES = {"anyVehicle": "", "heavyVehicle": "pesados", "bus": "autobuses"}
_MANAGEMENT = {
    "roadClosed": "Vía cortada",
    "carriagewayClosures": "Calzada cerrada",
    "laneClosures": "Carril cerrado",
    "doNotUseSpecifiedLanesOrCarriageways": "No usar carriles/calzada",
}
_INSTRUCTIONS = {"noOvertaking": "No adelantar", "driveCarefully": "Precaución"}


def _measure(event: Event) -> str | None:
    """Traduce una única medida explícita, con obligatoriedad y vehículo.

    Devuelve None si no es posible expresarla sin perder condiciones.
    No interpreta categorías históricas como restricciones universales.
    """
    r = dict(event.metadata.get("datex_restrictions", {}))
    if r.pop("complianceOption", None) != ["mandatory"]:
        return None
    groups = event.metadata.get("datex_vehicle_conditions", [])
    if len(groups) != 1 or groups[0].get("name") != "forVehiclesWithCharacteristicsOf":
        return None
    children = groups[0].get("children", [])
    if len(children) != 1 or set(children[0]) != {"name", "value"}:
        return None
    if children[0]["name"] != "vehicleType" or children[0]["value"] not in _VEHICLES:
        return None
    vehicle = _VEHICLES[children[0]["value"]]
    if set(r) == {"roadOrCarriagewayOrLaneManagementType"}:
        values = r["roadOrCarriagewayOrLaneManagementType"]
        if len(values) != 1 or values[0] not in _MANAGEMENT:
            return None
        detail = _MANAGEMENT[values[0]]
        # No confundir cierre de carriles/calzada con corte total de carretera.
        if vehicle:
            detail += f": {vehicle}"
    elif set(r) == {"winterEquipmentManagementType"} and r["winterEquipmentManagementType"] == ["useSnowChainsOrTyres"]:
        detail = "Cadenas o neum. invierno oblig."
    elif set(r) == {"generalInstructionToRoadUsersType"}:
        values = r["generalInstructionToRoadUsersType"]
        if len(values) != 1 or values[0] not in _INSTRUCTIONS:
            return None
        detail = _INSTRUCTIONS[values[0]]
    elif set(r) == {"speedManagementType", "temporarySpeedLimit"} and r["speedManagementType"] == ["speedRestrictionInOperation"]:
        values = r["temporarySpeedLimit"]
        if len(values) != 1 or classify_datex_measure(event.metadata, event.category)["quality_flags"]:
            return None
        number = float(values[0])
        if not math.isfinite(number):
            return None
        detail = f"Máx. {number:g} km/h"
    else:
        return None
    if vehicle and "roadOrCarriagewayOrLaneManagementType" not in r:
        detail += f": {vehicle}"
    return detail


def format_datex_group(events: list[Event], route: str, change: str,
                       max_bytes: int = 140) -> str | None:
    """Construye un mensaje completo UTF-8 o devuelve None (envío individual).

    Se exige homogeneidad de categoría, severidad, verificación y ámbito.
    Las medidas, el tramo, el sentido y la fuente tienen prioridad sobre
    municipio y mapa. No se recortan restricciones ni se generan URLs parciales.
    """
    if not events or change not in {"new", "updated", "resolved"}:
        return None
    first = events[0]
    key = notification_group_key(first, route)
    if not key.startswith("dgt_group:") or any(
        e.source != "dgt_datex" or notification_group_key(e, route) != key
        or (e.category, e.severity, e.verification, e.municipality, e.province,
            e.latitude, e.longitude) !=
        (first.category, first.severity, first.verification, first.municipality, first.province,
            first.latitude, first.longitude)
        for e in events
    ):
        return None
    if any(e.expected_end for e in events):
        # No omitir una fecha de fin ni confundir duraciones de las medidas.
        return None
    scope = _scope(first)
    if scope is None:
        return None
    location = scope["location"]
    if location.get("lane_usages") != ["allLanesCompleteCarriageway"] or location.get("carriageways") != ["unspecifiedCarriageway"]:
        return None
    # El comentario libre puede contener restricciones no estructuradas.
    # El parser usa la descripción semántica inglesa si no hay comentario;
    # limitar la consolidación a las descripciones reconstruibles conocidas.
    details = []
    for e in events:
        cause = e.metadata.get("datex_cause", {})
        restrictions = e.metadata.get("datex_restrictions", {})
        semantic = " ".join(filter(None, (
            e.metadata.get("datex_record_type"),
            *cause.get("causeType", [])[:1],
            *restrictions.get("roadOrCarriagewayOrLaneManagementType", [])[:1],
            *cause.get("poorEnvironmentType", [])[:1],
        )))
        if e.description != _humanize(semantic) or e.title != _title_for(e.category):
            return None
        detail = _measure(e)
        if detail is None:
            return None
        details.append(detail)
    # Combinar sólo las dos prohibiciones selectivas explícitas equivalentes.
    if "No usar carriles/calzada: pesados" in details and "No usar carriles/calzada: autobuses" in details:
        details = [d for d in details if d not in {
            "No usar carriles/calzada: pesados", "No usar carriles/calzada: autobuses"}]
        details.append("No usar carril/calzada: pesados y buses")
    details = sorted(set(details))
    directions = {"both": "ambos", "positive": "sentido positivo",
                  "negative": "sentido negativo"}
    direction = directions[scope["segment"]["road_directions"][0]]
    start, end = (scope["endpoints"][p]["kilometre"] for p in ("from", "to"))
    place = f"{first.road} km {start:g}-{end:g} ({direction})"
    label = CATEGORY_LABELS[first.category]
    if first.category in {"lane_closed", "road_closed"} and any(": " in d for d in details):
        label = "RESTRICCIÓN VIAL"
    severity = SEVERITY_LABELS[first.severity]
    prefix = {"new": "NUEVA", "updated": "ACTUALIZACIÓN", "resolved": "FINALIZADA"}[change]
    route_label = {"meteo": "METEO", "servicios": "SERV", "emergencias": "EMERG"}[route]
    header = f"{prefix} · {route_label}\n{severity} · {label}"
    body = "; ".join(details)
    def build(population: str, map_url: str) -> str:
        return "\n".join(filter(None, (header, place, population, body, map_url, "DGT")))
    # Usar municipio del evento autorizado, no extender el área seleccionada.
    population = first.municipality or first.province
    message = build(population, "")
    if len(message.encode("utf-8")) > max_bytes:
        message = build("", "")
    if len(message.encode("utf-8")) > max_bytes:
        return None
    url = google_maps_url(first)
    candidate = build(population if message == build(population, "") else "", url)
    return candidate if url and len(candidate.encode("utf-8")) <= max_bytes else message


def build_datex_aprs_event(
    events: list[Event],
    route: str,
    change: str,
) -> Event:
    """Construye un evento virtual para las salidas APRS.

    Uso:
        build_datex_aprs_event(members, route, change)

    Parámetros:
        events: medidas originales del grupo autorizado.
        route: ruta lógica de notificación.
        change: nueva, actualización o finalización.

    Conserva categoría, severidad, ámbito e identidad
    semántica. No modifica los eventos originales ni
    registra el evento virtual en el inventario DGT.
    """
    from .datex_grouping import consolidate_authorized_group

    if not events:
        raise ValueError("Grupo DATEX vacío")

    if change not in {"new", "updated", "resolved"}:
        raise ValueError("Cambio DATEX no válido")

    # Reutilizar las comprobaciones del formateador
    # consolidado antes de construir el evento virtual.
    if not format_datex_group(events, route, change, 140):
        raise ValueError("Grupo DATEX no representable")

    first = events[0]
    group = consolidate_authorized_group(route, events)
    scope = _scope(first)

    if scope is None:
        raise ValueError("Ámbito DATEX desconocido")

    start, end = (
        scope["endpoints"][p]["kilometre"]
        for p in ("from", "to")
    )

    directions = {
        "both": "ambos",
        "positive": "sentido +",
        "negative": "sentido -",
    }

    direction = directions[
        scope["segment"]["road_directions"][0]
    ]

    details = sorted({
        detail
        for event in events
        if (detail := _measure(event)) is not None
    })

    # Copia independiente: nunca alterar los registros DGT.
    payload = first.to_dict()

    payload.update({
        "event_id": group["key"],
        "source_event_id": group["key"],
        "severity": group["severity"],
        "status": (
            "resolved" if change == "resolved"
            else "active"
        ),
        "fingerprint": group["key"],
        "raw_hash": group["semantic_hash"],
        "metadata": {
            **payload.get("metadata", {}),
            "datex_aprs_group": {
                "key": group["key"],
                "change": change,
                "route": route,
                "start": start,
                "end": end,
                "direction": direction,
                "details": details,
                "member_ids": group["event_ids"],
            },
        },
    })

    return Event.from_dict(payload)
