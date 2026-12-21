from __future__ import annotations

from datetime import datetime
import math
import unicodedata

from .models import Event


CATEGORY_LABELS = {
    "wildfire": "INCENDIO", "urban_fire": "INCENDIO URBANO",
    "industrial_fire": "INCENDIO INDUSTRIAL", "traffic_collision": "COLISIÓN",
    "road_closed": "CORTE DE TRÁFICO", "lane_closed": "CARRIL CERRADO",
    "traffic_obstruction": "AFECCIÓN VIAL", "flood": "INUNDACIÓN",
    "storm": "TORMENTA", "snow": "NIEVE", "strong_wind": "VIENTO",
    "extreme_temperature": "TEMPERATURA EXTREMA", "chemical": "RIESGO QUÍMICO",
    "power_outage": "CORTE ELÉCTRICO", "water_outage": "CORTE DE AGUA",
    "gas_outage": "CORTE DE GAS", "public_safety": "SEGURIDAD",
    "civil_protection": "PROTECCIÓN CIVIL", "earthquake": "TERREMOTO",
    "tsunami": "TSUNAMI", "volcanic": "VOLCÁN", "landslide": "DESLIZAMIENTO",
    "other": "INCIDENCIA",
}

SEVERITY_LABELS = {
    "low": "BAJA", "medium": "MEDIA", "high": "ALTA", "critical": "CRÍTICA",
}

SOURCE_LABELS = {
    "municipal_json": "Ayto. Zaragoza",
    "dgt_datex": "DGT",
    "aemet": "AEMET",
    "nasa_firms": "NASA FIRMS",
    "copernicus_effis": "EFFIS",
    "ran": "Protección Civil",
    "infoar": "INFOAR",
    "ign_earthquakes": "IGN",
}

APRS_CATEGORY_LABELS = {
    "wildfire": "INCENDIO", "urban_fire": "INCENDIO URB",
    "industrial_fire": "INCENDIO IND", "traffic_collision": "COLISION",
    "road_closed": "CORTE VIA", "lane_closed": "CARRIL CERRADO",
    "traffic_obstruction": "AFECCION VIAL", "flood": "INUNDACION",
    "storm": "TORMENTA", "snow": "NIEVE", "strong_wind": "VIENTO",
    "extreme_temperature": "TEMP EXTREMA", "chemical": "RIESGO QUIMICO",
    "power_outage": "CORTE ELECTRICO", "water_outage": "CORTE AGUA",
    "gas_outage": "CORTE GAS", "public_safety": "SEGURIDAD",
    "civil_protection": "PROT CIVIL", "earthquake": "TERREMOTO",
    "tsunami": "TSUNAMI", "volcanic": "VOLCAN", "landslide": "DESLIZAMIENTO",
    "other": "INCIDENCIA",
}

APRS_TERMINAL_STATUSES = {"resolved", "cancelled", "expired", "closed"}


def _aprs_datex_group_text(
    event: Event,
    limit: int,
) -> str:
    """
    Genera un resumen APRS ASCII de un grupo DATEX autorizado.

    Preserva estado, categoria, carretera, tramo y sentido.

    Las restricciones selectivas nunca se presentan como
    cierres universales.

    Las medidas solo se resumen cuando no caben completas.
    No modifica los datos originales ni los formatos Mesh.
    """

    group = event.metadata["datex_aprs_group"]

    prefix = {
        "new": "NUEVA",
        "updated": "ACT",
        "resolved": "FIN",
    }[group["change"]]

    if event.severity == "critical":
        prefix += " CRIT"

    details = [
        _aprs_ascii_text(detail)
        for detail in group.get("details", [])
    ]

    original_count = len(details)

    category = APRS_CATEGORY_LABELS.get(
        event.category, "INCIDENCIA"
    )

    # La presencia de condiciones selectivas impide
    # presentar la incidencia como un cierre universal.
    if (
        event.category in {"lane_closed", "road_closed"}
        and any(": " in detail for detail in details)
    ):
        category = "RESTR VIAL"

    # Compactar exclusivamente prohibiciones selectivas
    # explicitamente conocidas y equivalentes.
    #
    # No combinar restricciones de clases diferentes.
    prohibited = {
        "No usar carriles/calzada: pesados": "pesados",
        "No usar carriles/calzada: autobuses": "buses",
    }

    if (
        event.category in {"lane_closed", "road_closed"}
        and details
        and set(details).issubset(prohibited)
    ):
        vehicles = {
            prohibited[detail]
            for detail in details
        }

        ordered = [
            vehicle
            for vehicle in ("pesados", "buses")
            if vehicle in vehicles
        ]

        details = [" y ".join(ordered)]
        category = "RESTR VIAL"

    header = _aprs_ascii_text(
        f"DGT {prefix} {category}"
    )

    place = _aprs_ascii_text(
        f"{event.road} km "
        f"{group['start']:g}-{group['end']:g} "
        f"{group['direction']}"
    )

    mandatory = f"{header} {place}"

    full = mandatory

    if details:
        full += " | " + "; ".join(details)

    if len(full) <= limit:
        return full

    # No representar una seleccion parcial como
    # el conjunto completo de restricciones.

    summary = f"{mandatory} | {original_count} medidas"

    if len(summary) <= limit:
        return summary

    summary = f"{mandatory} | RESUMEN"

    if len(summary) <= limit:
        return summary

    if len(mandatory) <= limit:
        return mandatory

    # No recortar intervalos kilometricos ni inventar
    # una descripcion de cierre cuando no hay espacio.
    fallback = _aprs_ascii_text(
        f"DGT {prefix} {event.road} AVISO RESUMIDO"
    )

    if len(fallback) <= limit:
        return fallback

    return f"DGT {prefix} AVISO RESUMIDO"[:limit]


def aprs_emergency_text(event: Event, max_chars: int = 67) -> str:
    """Construye el texto APRS compacto de una emergencia.

    Para FIRMS delega en ``_aprs_firms_text``. El resto de fuentes conserva
    exactamente la semántica histórica EMERG/CRIT/FIN.
    """
    limit = max(24, int(max_chars or 67))

    # Los eventos DGT individuales mantienen el formato
    # histórico. Sólo los grupos virtuales usan el nuevo.
    if (
        event.source == "dgt_datex"
        and event.metadata.get("datex_aprs_group")
    ):
        return _aprs_datex_group_text(event, limit)

    if event.source == "nasa_firms" and event.category == "wildfire":
        return _aprs_firms_text(event, limit)

    status = str(event.status or "active").strip().lower()
    if status in APRS_TERMINAL_STATUSES:
        prefix = "FIN"
    elif str(event.severity or "").strip().lower() == "critical":
        prefix = "CRIT"
    else:
        prefix = "EMERG"

    category = APRS_CATEGORY_LABELS.get(event.category, "INCIDENCIA")
    mandatory = _aprs_ascii_text(f"{prefix} {category}")
    if len(mandatory) >= limit:
        return mandatory[:limit].rstrip()

    road = _aprs_ascii_text(event.road)
    if road and event.kilometre is not None:
        road = f"{road} km {event.kilometre:g}"
    municipality = _aprs_ascii_text(event.municipality)
    province = _aprs_ascii_text(event.province)
    candidates: list[str] = []
    if road:
        candidates.append(road)
    if municipality:
        candidates.append(municipality)
    elif province:
        candidates.append(province)

    title = _aprs_ascii_text(event.title)
    normalized_category = category.casefold()
    normalized_location = " ".join(candidates).casefold()
    if (
        title
        and title.casefold() not in {"incidencia", normalized_category}
        and title.casefold() not in normalized_location
        and normalized_category not in title.casefold()
    ):
        candidates.append(title)
    return _aprs_join_candidates(mandatory, candidates, limit, separator=" | ")


def _aprs_firms_prefix(event: Event) -> str:
    """Devuelve el prefijo operativo FIRMS sin alterar compatibilidad histórica.

    Prioridad:
      1. estados terminales -> FIN;
      2. v7.0.59 ``firms_phase=initial`` -> INICIO;
      3. v7.0.59 ``firms_phase=growth`` -> AUMENTO;
      4. eventos FIRMS antiguos sin fase -> CRIT/EMERG como hasta ahora.

    ``stable`` no debería llegar al dispatcher porque mantiene el ``raw_hash``;
    si se formatea manualmente conserva EMERG/CRIT para no introducir un estado
    APRS nuevo en datos históricos.
    """
    status = str(event.status or "active").strip().lower()
    if status in APRS_TERMINAL_STATUSES:
        return "FIN"
    phase = str(event.metadata.get("firms_phase") or "").strip().lower()
    if phase == "initial":
        return "INICIO"
    if phase == "growth":
        return "AUMENTO"
    if str(event.severity or "").strip().lower() == "critical":
        return "CRIT"
    return "EMERG"


def _aprs_firms_text(event: Event, limit: int) -> str:
    """Formatea FIRMS para APRS-IS clásico y APRS RF ampliado.

    Mantiene siempre prefijo, ``INCENDIO SAT`` y coordenadas. Desde v7.0.59
    refleja ``initial``/``growth`` y, cuando existe crecimiento, muestra la
    evolución DET/FRP/EXT usando ``previous_*`` y ``latest_*``. Con 67 caracteres
    prioriza estado, coordenadas y evolución esencial; con presupuesto RF mayor
    añade población, distancia, confianza, satélite y métricas restantes.
    """
    prefix = _aprs_firms_prefix(event)
    mandatory = _aprs_ascii_text(f"{prefix} INCENDIO SAT")
    candidates: list[str] = []

    if event.latitude is not None and event.longitude is not None:
        try:
            latitude = float(event.latitude)
            longitude = float(event.longitude)
            if math.isfinite(latitude) and math.isfinite(longitude):
                candidates.append(f"{latitude:.4f},{longitude:.4f}")
        except (TypeError, ValueError):
            pass

    phase = str(event.metadata.get("firms_phase") or "").strip().lower()
    previous_count = _metadata_int(event, "previous_detection_count")
    latest_count = _metadata_int(event, "latest_detection_count")
    if latest_count <= 0:
        latest_count = _metadata_int(event, "detection_count")
    previous_frp = _metadata_float(event, "previous_frp_total_mw")
    latest_frp = _metadata_float(event, "latest_frp_total_mw")
    if latest_frp is None:
        latest_frp = _metadata_float(event, "frp_total_mw")
    previous_extent = _metadata_float(event, "previous_extent_km")
    latest_extent = _metadata_float(event, "latest_extent_km")
    if latest_extent is None:
        latest_extent = _metadata_float(event, "cluster_extent_km")
    reasons = {
        str(value).strip().lower()
        for value in (event.metadata.get("growth_reasons") or [])
        if str(value).strip()
    }

    if phase == "growth":
        if "detections" in reasons and latest_count > 0:
            if previous_count > 0:
                candidates.append(f"DET {previous_count}>{latest_count}")
            else:
                candidates.append(f"DET {latest_count}")
        if "frp" in reasons and latest_frp is not None:
            if limit > 67 and previous_frp is not None:
                candidates.append(f"FRP {previous_frp:g}>{latest_frp:g}MW")
            else:
                candidates.append(f"FRP {latest_frp:g}MW")
        if "extent" in reasons and latest_extent is not None:
            if limit > 67 and previous_extent is not None:
                candidates.append(f"EXT {previous_extent:g}>{latest_extent:g}km")
            else:
                candidates.append(f"EXT {latest_extent:g}km")

    nearest_population = _aprs_ascii_text(event.metadata.get("nearest_population"))
    nearest_distance = _metadata_float(event, "nearest_population_distance_km")
    province = _aprs_ascii_text(event.province)
    if nearest_population:
        if limit <= 67:
            available_name = _aprs_word_trim(nearest_population, 10)
            candidates.append(f"CERCA {available_name}")
        else:
            reference = f"CERCA {nearest_population}"
            if province:
                reference += f",{province}"
            if nearest_distance is not None:
                reference += f" {nearest_distance:g}km"
            candidates.append(reference)
    elif province and limit > 67:
        candidates.append(province)

    count = _metadata_int(event, "detection_count")
    if phase != "growth" or "detections" not in reasons:
        if count > 0:
            candidates.append(f"DET {count}")

    frp_max = _metadata_float(event, "frp_max_mw")
    if frp_max is None:
        frp_max = _metadata_float(event, "frp_mw")
    if phase != "growth" or "frp" not in reasons:
        if frp_max is not None:
            candidates.append(f"FRP {frp_max:g}MW")

    confidence = _aprs_ascii_text(
        event.metadata.get("confidence_label") or event.metadata.get("confidence")
    )
    if confidence:
        confidence_alias = {
            "low": "L", "l": "L", "nominal": "N", "n": "N",
            "high": "H", "h": "H",
        }.get(confidence.casefold(), confidence[:1].upper())
        candidates.append(f"CONF {confidence_alias}")

    satellite = _aprs_ascii_text(event.metadata.get("satellite"))
    if satellite:
        candidates.append(satellite)

    frp_total = _metadata_float(event, "frp_total_mw")
    if frp_total is not None and count > 1 and (phase != "growth" or "frp" not in reasons):
        candidates.append(f"FRP TOT {frp_total:g}MW")

    return _aprs_join_candidates(mandatory, candidates, limit, separator=" ")


def _aprs_word_trim(value: str, maximum: int) -> str:
    """Compacta un nombre APRS sin dejar una palabra parcial o preposición final."""
    text = " ".join(str(value or "").split())
    if not text or maximum <= 0:
        return ""
    if len(text) <= maximum:
        return text
    words = text.split()
    selected: list[str] = []
    for word in words:
        candidate = " ".join(selected + [word])
        if len(candidate) > maximum:
            break
        selected.append(word)
    trailing_connectors = {"a", "al", "de", "del", "el", "la", "las", "los", "y"}
    while len(selected) > 1 and selected[-1].casefold() in trailing_connectors:
        selected.pop()
    if selected:
        return " ".join(selected)
    return text[:maximum].rstrip(" ,.;:-")


def _aprs_join_candidates(mandatory: str, candidates: list[str], limit: int, *, separator: str) -> str:
    """Añade campos APRS por prioridad respetando estrictamente ``limit``."""
    result = mandatory
    for candidate in candidates:
        candidate = " ".join(str(candidate or "").split())
        if not candidate:
            continue
        remaining = limit - len(result) - len(separator)
        if remaining <= 0:
            break
        if len(candidate) <= remaining:
            result += separator + candidate
            continue
        if result == mandatory and remaining >= 6:
            result += separator + candidate[:remaining].rstrip(" ,.;:-")
        break
    return result[:limit].rstrip(" ,.;:-")


def _metadata_float(event: Event, key: str) -> float | None:
    """Obtiene un metadato numérico sin propagar datos defectuosos al formato."""
    try:
        value = event.metadata.get(key)
        return None if value is None else float(value)
    except (TypeError, ValueError):
        return None


def _metadata_int(event: Event, key: str) -> int:
    """Obtiene un entero positivo de los metadatos del evento."""
    try:
        return max(0, int(event.metadata.get(key) or 0))
    except (TypeError, ValueError):
        return 0


def _aprs_ascii_text(value: str) -> str:
    """Normaliza texto a ASCII imprimible y compacta espacios para APRS."""
    text = unicodedata.normalize("NFKD", str(value or ""))
    text = text.encode("ascii", "ignore").decode("ascii", "ignore")
    text = "".join(ch if 32 <= ord(ch) <= 126 and ch not in "|~{" else " " for ch in text)
    return " ".join(text.split())


def format_event(event: Event) -> list[str]:
    label = CATEGORY_LABELS.get(event.category, "INCIDENCIA")
    severity = SEVERITY_LABELS.get(event.severity, event.severity.upper())
    lines = [f"{severity} · {label}", event.title]
    location = " ".join(part for part in (
        event.road, f"km {event.kilometre:g}" if event.kilometre is not None else "",
    ) if part)
    place = ", ".join(part for part in (event.municipality, event.province) if part)
    if location:
        lines.append(location)
    if place:
        lines.append(place)
    if event.description and event.description != event.title:
        lines.append(event.description)
    if event.verification == "satellite_detection":
        lines.append("Detección térmica no confirmada oficialmente.")
    map_url = google_maps_url(event)
    if map_url:
        lines.append(f"Mapa: {map_url}")
    lines.append(f"Fuente: {source_label(event.source)}")
    return lines


def source_label(source: str) -> str:
    return SOURCE_LABELS.get(source, source.replace("_", " ").strip().title())


def google_maps_url(event: Event) -> str:
    """Devuelve un enlace compacto solo para coordenadas geográficas válidas."""
    if event.latitude is None or event.longitude is None:
        return ""
    latitude = float(event.latitude)
    longitude = float(event.longitude)
    if (
        not math.isfinite(latitude) or not math.isfinite(longitude)
        or not -90 <= latitude <= 90 or not -180 <= longitude <= 180
    ):
        return ""
    return "https://maps.google.com/?q=" f"{_coordinate(latitude)},{_coordinate(longitude)}"


def short_date(value: str) -> str:
    if not value:
        return ""
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).strftime("%d/%m")
    except ValueError:
        return value[:10]


def compact_messages(events: list[Event], max_bytes: int = 140, prefix: str = "EMERG") -> list[str]:
    """Genera un mensaje autocontenido por evento, nunca una parte huérfana."""
    if not events:
        return [f"{prefix}\nSin emergencias activas."]
    total = len(events)
    return [
        _compact_event(event, prefix if total == 1 else f"{prefix} [{index}/{total}]", max_bytes)
        for index, event in enumerate(events, 1)
    ]


def byte_chunks(events: list[Event], max_bytes: int = 140) -> list[str]:
    """Compatibilidad: las consultas DM usan el formato compacto."""
    return compact_messages(events, max_bytes=max_bytes, prefix="EMERG")


def _firms_mesh_phase(event: Event) -> str:
    """Devuelve la fase FIRMS que debe ser obligatoria en mensajes Mesh.

    Solo actúa para ``nasa_firms/wildfire``. Los estados terminales tienen
    prioridad y se muestran como ``FIN``. Las fases ``initial`` y ``growth`` se
    muestran como ``INICIO`` y ``AUMENTO``. ``stable`` y los eventos legacy no
    añaden un estado artificial porque no son avisos notificables por sí mismos.
    """
    if event.source != "nasa_firms" or event.category != "wildfire":
        return ""
    status = str(event.status or "active").strip().lower()
    if status in APRS_TERMINAL_STATUSES:
        return "FIN"
    phase = str(event.metadata.get("firms_phase") or "").strip().lower()
    if phase == "initial":
        return "INICIO"
    if phase == "growth":
        return "AUMENTO"
    return ""


def _firms_mesh_growth_detail(event: Event) -> str:
    """Resume DET/FRP/EXT de un crecimiento FIRMS para Mesh sin excederse.

    Las métricas usan valores previo>actual cuando están disponibles, haciendo
    explícita la causa del aviso sin depender del título o descripción.
    """
    phase = str(event.metadata.get("firms_phase") or "").strip().lower()
    if phase != "growth":
        return ""
    reasons = {
        str(value).strip().lower()
        for value in (event.metadata.get("growth_reasons") or [])
        if str(value).strip()
    }
    parts: list[str] = []
    previous_count = _metadata_int(event, "previous_detection_count")
    latest_count = _metadata_int(event, "latest_detection_count") or _metadata_int(event, "detection_count")
    if "detections" in reasons and latest_count > 0:
        parts.append(f"DET {previous_count}>{latest_count}" if previous_count > 0 else f"DET {latest_count}")

    previous_frp = _metadata_float(event, "previous_frp_total_mw")
    latest_frp = _metadata_float(event, "latest_frp_total_mw")
    if latest_frp is None:
        latest_frp = _metadata_float(event, "frp_total_mw")
    if "frp" in reasons and latest_frp is not None:
        parts.append(
            f"FRP {previous_frp:g}>{latest_frp:g}MW"
            if previous_frp is not None else f"FRP {latest_frp:g}MW"
        )

    previous_extent = _metadata_float(event, "previous_extent_km")
    latest_extent = _metadata_float(event, "latest_extent_km")
    if latest_extent is None:
        latest_extent = _metadata_float(event, "cluster_extent_km")
    if "extent" in reasons and latest_extent is not None:
        parts.append(
            f"EXT {previous_extent:g}>{latest_extent:g}km"
            if previous_extent is not None else f"EXT {latest_extent:g}km"
        )
    return " · ".join(parts)


def _compact_event(event: Event, header: str, max_bytes: int) -> str:
    """Construye un mensaje compacto sin generar nunca URLs parciales.

    Para NASA FIRMS, ``INICIO/AUMENTO/FIN`` se integra en la cabecera obligatoria.
    Cuando el foco aumenta, DET/FRP/EXT tienen prioridad sobre el enlace de mapa:
    si ambos no caben en 140 bytes se conserva la evolución y se omite el mapa.
    El resto de fuentes conserva exactamente el formato histórico.
    """
    severity = SEVERITY_LABELS.get(event.severity, event.severity.upper())
    category = CATEGORY_LABELS.get(event.category, "INCIDENCIA")
    place = _compact_place(event)
    detail = _sentence(event.description, 72)
    end = short_date(event.expected_end)
    source = source_label(event.source)
    map_url = google_maps_url(event)

    firms_phase = _firms_mesh_phase(event)
    required_header = f"{firms_phase} · {header}" if firms_phase else header
    required = [required_header, f"{severity} · {category}", _trim_text(place or event.title, 55)]
    footer = " · ".join(part for part in (f"Hasta {end}" if end else "", source) if part)
    optional: list[str] = []

    growth_detail = _firms_mesh_growth_detail(event)
    if growth_detail:
        optional.append(growth_detail)
    if place and event.title and event.title.casefold() not in place.casefold():
        optional.append(_trim_text(event.title, 52))
    if detail and detail.casefold() != event.title.casefold():
        optional.append(detail)

    # En crecimiento FIRMS la evolución es operacionalmente más importante que
    # el enlace del mapa. Coordenadas y mapa siguen disponibles en Control Panel,
    # mientras APRS conserva siempre las coordenadas en su formatter específico.
    include_map = bool(map_url) and not bool(growth_detail)

    def build_lines() -> list[str]:
        return required + ([map_url] if include_map else []) + optional + ([footer] if footer else [])

    lines = build_lines()
    while len("\n".join(lines).encode("utf-8")) > max_bytes and optional:
        optional.pop()
        lines = build_lines()
    if len("\n".join(lines).encode("utf-8")) > max_bytes and include_map:
        include_map = False
        lines = build_lines()
    message = "\n".join(lines)
    if len(message.encode("utf-8")) <= max_bytes:
        return message
    fixed_lines = required[:2] + ([footer] if footer else [])
    fixed = "\n".join(fixed_lines)
    allowance = max(12, max_bytes - len(fixed.encode("utf-8")) - 1)
    required[2] = _trim_utf8(required[2], allowance)
    message = "\n".join(required + ([footer] if footer else []))
    return _trim_utf8(message, max_bytes)


def _compact_place(event: Event) -> str:
    road = event.road
    if road and event.kilometre is not None:
        road = f"{road} km {event.kilometre:g}"
    place = " · ".join(part for part in (road, event.municipality) if part)
    if not place and event.province:
        place = event.province
    return place


def _sentence(value: str, maximum: int) -> str:
    text = " ".join(str(value or "").split())
    for separator in (". ", "; ", "\n"):
        if separator in text:
            text = text.split(separator, 1)[0].rstrip(".")
            break
    return _trim_text(text, maximum)


def _trim_text(text: str, maximum: int) -> str:
    text = " ".join(str(text or "").split())
    if len(text) <= maximum:
        return text
    return text[:max(1, maximum - 1)].rstrip(" ,.;:-") + "…"


def _split_text(text: str, limit: int) -> list[str]:
    chunks: list[str] = []
    current = ""
    for line in text.splitlines():
        candidate = f"{current}\n{line}".strip()
        if current and len(candidate.encode("utf-8")) > limit:
            chunks.append(current)
            current = ""
        while len(line.encode("utf-8")) > limit:
            piece = _trim_utf8(line, limit)
            chunks.append(piece)
            line = line[len(piece):].lstrip()
        current = f"{current}\n{line}".strip()
    if current:
        chunks.append(current)
    return chunks


def _trim_utf8(text: str, limit: int) -> str:
    encoded = text.encode("utf-8")
    if len(encoded) <= limit:
        return text
    return encoded[:limit].decode("utf-8", errors="ignore").rstrip()


def _coordinate(value: float) -> str:
    return f"{value:.5f}".rstrip("0").rstrip(".")
