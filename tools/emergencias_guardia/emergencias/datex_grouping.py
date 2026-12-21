"""Agrupación conservadora de registros DGT ya autorizados para notificación.

No clasifica, modifica eventos, consulta fuentes ni transmite. El llamador
debe proporcionar únicamente eventos vigentes y autorizados, con su ruta.
"""
from __future__ import annotations

import hashlib
import json
import math
from collections import defaultdict
from typing import Iterable

from .models import Event, clean_text


def _scope(event: Event) -> dict | None:
    """Obtiene un ámbito lineal inequívoco; ante dudas no agrupa.

    Conserva el orden de extremos, sentidos, carriles y calzadas. No utiliza
    proximidad geográfica ni deduce un sentido ausente. Las condiciones de
    vehículos son medidas, no identidad geográfica.
    """
    locations = event.metadata.get("datex_locations")
    if not isinstance(locations, list) or len(locations) != 1:
        return None
    location = locations[0]
    if not isinstance(location, dict):
        return None
    segments = location.get("segments")
    if not isinstance(segments, list) or len(segments) != 1:
        return None
    segment = segments[0]
    if not isinstance(segment, dict):
        return None
    roads = location.get("roads", [])
    if not isinstance(roads, list) or not roads:
        return None
    road = clean_text(event.road).upper()
    if not road or {clean_text(value).upper() for value in roads} != {road}:
        return None
    directions = segment.get("road_directions", [])
    if not isinstance(directions, list) or len(set(directions)) != 1:
        return None
    if directions[0] not in {"both", "positive", "negative"}:
        return None
    endpoints = {}
    for name in ("from", "to"):
        points = segment.get(name)
        if not isinstance(points, list) or len(points) != 1:
            return None
        point = points[0]
        if not isinstance(point, dict):
            return None
        # Exigir kilómetros y coordenadas explícitos en ambos extremos.
        for field in ("kilometre", "latitude", "longitude"):
            value = point.get(field)
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return None
            if not math.isfinite(value):
                return None
        if not -90 <= point["latitude"] <= 90 or not -180 <= point["longitude"] <= 180:
            return None
        endpoints[name] = {key: float(point[key]) for key in
                           ("kilometre", "latitude", "longitude")}
    return {
        "road": road,
        "location": {key: value for key, value in location.items()
                     if key != "segments"},
        "segment": {key: value for key, value in segment.items()
                    if key not in {"from", "to"}},
        "endpoints": endpoints,
    }


def notification_group_key(event: Event, route: str) -> str:
    """Devuelve identidad estable por situación, ámbito y ruta autorizada.

    Sin ámbito inequívoco, conserva la identidad individual. No incorpora
    versión, severidad ni contenido de las medidas: sus cambios se tratarán
    posteriormente como actualizaciones de la misma agrupación.
    """
    situation = clean_text(event.metadata.get("datex_situation_id"))
    scope = _scope(event) if event.source == "dgt_datex" and situation else None
    if scope is None or route not in {"meteo", "servicios", "emergencias"}:
        return event.event_id
    identity = {"source": event.source, "situation": situation,
                "route": route, "scope": scope}
    encoded = json.dumps(identity, sort_keys=True, ensure_ascii=False,
                         allow_nan=False).encode("utf-8")
    return "dgt_group:" + hashlib.sha256(encoded).hexdigest()


def group_authorized_events(
    routed_events: Iterable[tuple[Event, str]],
) -> dict[tuple[str, str], list[Event]]:
    """Agrupa pares (evento vigente autorizado, ruta) sin alterar los eventos.

    Devuelve un diccionario por (ruta, identidad). Mantiene todos los registros
    originales y un orden determinista por identificador dentro de cada grupo.
    """
    groups = defaultdict(list)
    for event, route in routed_events:
        groups[(route, notification_group_key(event, route))].append(event)
    return {key: sorted(events, key=lambda event: event.event_id)
            for key, events in sorted(groups.items())}


def consolidate_authorized_group(route: str, events: Iterable[Event]) -> dict:
    """Consolida un grupo DGT previamente autorizado, sin modificar sus eventos.

    Uso: consolidate_authorized_group(route, events).
    Conserva categorías, severidades y condiciones de cada medida. La huella
    excluye identificadores y versiones únicamente para ámbitos inequívocos.
    No autoriza transportes secundarios ni genera mensajes o escrituras.
    """
    from .models import SEVERITY_RANK

    items = list(events)
    if not items or any(event.source != "dgt_datex" for event in items):
        raise ValueError("Se requiere un grupo DGT no vacío")
    if route not in {"meteo", "servicios", "emergencias"}:
        raise ValueError("Ruta no válida")
    keys = {notification_group_key(event, route) for event in items}
    if len(keys) != 1:
        raise ValueError("Los registros no pertenecen al mismo grupo")
    key = next(iter(keys))

    def encode(value):
        """Serialización determinista sin alterar el orden lógico de condiciones."""
        return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)

    measures = {}
    for event in items:
        # Conservar texto y condiciones completas: no deducir equivalencias
        # entre árboles de condiciones ni descartar restricciones desconocidas.
        measure = {
            "category": event.category,
            "severity": event.severity,
            "status": event.status,
            "verification": event.verification,
            "title": event.title,
            "description": event.description,
            "road": event.road,
            "kilometre": event.kilometre,
            "municipality": event.municipality,
            "province": event.province,
            "autonomous_region": event.autonomous_region,
            "latitude": event.latitude,
            "longitude": event.longitude,
            "expected_end": event.expected_end,
            "metadata": {
                name: value for name, value in event.metadata.items()
                if name not in {"datex_record_version", "missing_fetches"}
            },
        }
        encoded = encode(measure)
        measures[encoded] = json.loads(encoded)

    ordered = [measures[value] for value in sorted(measures)]
    payload = {"schema": 1, "route": route, "key": key, "measures": ordered}
    return {
        **payload,
        "event_ids": sorted({event.event_id for event in items}),
        "categories": sorted({event.category for event in items}),
        "severity": max((event.severity for event in items), key=SEVERITY_RANK.__getitem__),
        "semantic_hash": hashlib.sha256(encode(payload).encode("utf-8")).hexdigest(),
    }
