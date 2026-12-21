from __future__ import annotations

import hashlib
import math
import xml.etree.ElementTree as ET
from typing import Iterable

from ..models import Event, clean_text, fold_text
from .base import HttpSource, SourceError


CATEGORY_PATTERNS = (
    ("traffic_collision", ("accident", "collision", "accidente", "colision")),
    ("road_closed", (
        "roadclosed", "road closed", "carretera cortada", "roadclosure",
        "carriagewayclosures",
    )),
    ("lane_closed", (
        "laneclosed", "lane closed", "carril cerrado", "laneclosures",
        "intermittentshorttermlaneclosures", "donotusespecifiedlanesorcarriageways",
        "singlealternatelinetraffic", "narrowlanes",
    )),
    ("traffic_obstruction", ("obstruction", "obstacle", "vehicleobstruction", "abnormaltraffic")),
    ("wildfire", ("forestfire", "wildfire", "incendio forestal")),
    ("snow", ("snow", "nieve")), ("flood", ("flood", "inund")),
)


def local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def descendants(element: ET.Element, names: Iterable[str]) -> list[ET.Element]:
    wanted = {name.casefold() for name in names}
    return [node for node in element.iter() if local_name(node.tag).casefold() in wanted]


def first_text(element: ET.Element, *names: str) -> str:
    for node in descendants(element, names):
        if node.text and node.text.strip():
            return clean_text(node.text)
    return ""


def first_float(element: ET.Element, *names: str) -> float | None:
    value = first_text(element, *names)
    try:
        return float(value.replace(",", "."))
    except ValueError:
        return None


# Campos de medidas de tráfico conocidos. Se conservan sus códigos DATEX II
# sin traducirlos ni decidir todavía su categoría o ruta de propagación.
RESTRICTION_FIELDS = (
    "complianceOption",
    "roadOrCarriagewayOrLaneManagementType",
    "winterEquipmentManagementType",
    "speedManagementType",
    "temporarySpeedLimit",
    "generalInstructionToRoadUsersType",
)


def _xml_values(element: ET.Element, *names: str) -> list[str]:
    """Devuelve todos los textos explícitos de los campos, sin inferir valores.

    Se usa desde la extracción de metadatos para no perder valores repetidos
    (por ejemplo, varios carriles o tipos de vehículo). Respeta el orden XML.
    """
    return [
        clean_text(node.text) for node in descendants(element, names)
        if node.text and node.text.strip()
    ]


def _vehicle_condition(element: ET.Element) -> dict:
    """Conserva una condición de vehículo con su jerarquía y calificadores.

    Cada grupo se extrae por separado, sin mezclar condiciones de vehículos
    distintos ni interpretar rangos de peso o dimensiones.
    """
    result = {"name": local_name(element.tag)}
    value = clean_text(element.text)
    if value:
        result["value"] = value
    if element.attrib:
        result["attributes"] = {
            local_name(key): value for key, value in element.attrib.items()
        }
    if len(element):
        result["children"] = [_vehicle_condition(child) for child in element]
    return result


def _location_point(element: ET.Element) -> dict:
    """Extrae los datos de un extremo del tramo, sin rellenar ausencias."""
    result = {}
    for key, names in (
        ("kilometre", ("kilometerPoint", "kilometrePoint")),
        ("latitude", ("latitude",)),
        ("longitude", ("longitude",)),
    ):
        value = first_float(element, *names)
        if value is not None and math.isfinite(value):
            result[key] = value
    for key, names in (
        ("municipality", ("municipality", "town")),
        ("province", ("province", "administrativeArea")),
        ("autonomous_region", ("autonomousCommunity",)),
    ):
        value = first_text(element, *names)
        if value:
            result[key] = value
    return result


def _location_metadata(location: ET.Element) -> dict:
    """Extrae una referencia de ubicación, incluido el tramo lineal TPEG.

    Los extremos from/to se mantienen separados; no se ordenan ni se deduce
    un sentido a partir de sus kilómetros. El campo tpegDirectionRoad no se
    confunde con tpegDirection, que puede contener el valor unknown.
    """
    result = {}
    for key, names in (
        ("roads", ("roadNumber", "roadName")),
        ("road_directions", ("tpegDirectionRoad",)),
        ("tpeg_directions", ("tpegDirection",)),
        ("linear_location_types", ("tpegLinearLocationType",)),
        ("lane_usages", ("laneUsage",)),
        ("carriageways", ("carriageway",)),
    ):
        values = _xml_values(location, *names)
        if values:
            result[key] = values
    location_type = next(
        (value for key, value in location.attrib.items() if local_name(key) == "type"),
        "",
    )
    if location_type:
        result["type"] = location_type.rsplit(":", 1)[-1]
    # Se limita la búsqueda de extremos a cada ubicación lineal TPEG. No se
    # usan las coordenadas del registro completo como sustituto de un extremo.
    segments = []
    for linear in descendants(location, ("tpegLinearLocation",)):
        segment = {}
        for key, name in (
            ("road_directions", "tpegDirectionRoad"),
            ("tpeg_directions", "tpegDirection"),
            ("linear_location_types", "tpegLinearLocationType"),
        ):
            values = _xml_values(linear, name)
            if values:
                segment[key] = values
        for endpoint in ("from", "to"):
            points = [_location_point(node) for node in descendants(linear, (endpoint,))]
            if points:
                segment[endpoint] = points
        if segment:
            segments.append(segment)
    if segments:
        result["segments"] = segments
    return result


def _datex_metadata(
    record: ET.Element, record_type: str, situation_id: str,
) -> dict:
    """Extrae datos originales útiles para las fases posteriores de difusión.

    Parámetros: registro XML, tipo DATEX II e identificador explícito de su
    situación padre. Solo añade metadatos; el identificador, la categoría,
    los hashes históricos y los campos normalizados del evento no cambian.
    """
    metadata = {"datex_record_type": record_type}
    if situation_id:
        metadata["datex_situation_id"] = situation_id
    version = clean_text(record.attrib.get("version"))
    if version:
        metadata["datex_record_version"] = version
    locations = [
        _location_metadata(node)
        for node in descendants(record, ("locationReference",))
    ]
    if locations:
        metadata["datex_locations"] = locations
    restrictions = {
        name: values for name in RESTRICTION_FIELDS
        if (values := _xml_values(record, name))
    }
    if restrictions:
        metadata["datex_restrictions"] = restrictions
    conditions = [
        _vehicle_condition(node) for node in descendants(
            record, ("forVehiclesWithCharacteristicsOf",),
        )
    ]
    if conditions:
        metadata["datex_vehicle_conditions"] = conditions
    cause = {
        name: values for name in ("causeType", "poorEnvironmentType")
        if (values := _xml_values(record, name))
    }
    if cause:
        metadata["datex_cause"] = cause
    return metadata



def classify_datex_measure(metadata: dict, legacy_category: str) -> dict:
    """Clasifica medidas explícitas sin activar todavía nuevas rutas.

    Recibe los metadatos extraídos y la categoría histórica. Devuelve una
    propuesta de categoría y alertas de calidad; no modifica el evento.
    La activación queda pendiente de matriz y migración incremental.
    """
    restrictions = metadata.get("datex_restrictions", {})
    management = set(restrictions.get("roadOrCarriagewayOrLaneManagementType", []))
    winter = set(restrictions.get("winterEquipmentManagementType", []))
    speed = restrictions.get("temporarySpeedLimit", [])
    instructions = set(restrictions.get("generalInstructionToRoadUsersType", []))
    groups = metadata.get("datex_vehicle_conditions", [])
    # Solo un grupo explícitamente universal y sin calificadores permite
    # interpretar un cierre como no selectivo. La ausencia no implica todos.
    universal = bool(groups) and all(
        group.get("children") == [{"name": "vehicleType", "value": "anyVehicle"}]
        for group in groups
    )
    category = legacy_category
    issues = []
    if management & {"roadClosed", "carriagewayClosures", "laneClosures"}:
        if not universal:
            category = "traffic_restriction"
        elif "roadClosed" in management:
            category = "road_closed"
        else:
            category = "lane_closed"
    elif management & {
        "singleAlternateLineTraffic", "doNotUseSpecifiedLanesOrCarriageways",
        "narrowLanes", "newRoadworksLayout", "intermittentShortTermClosures",
        "useOfSpecifiedLanesOrCarriagewaysAllowed", "lanesDeviated",
        "weightRestrictionInOperation",
    } or speed or restrictions.get("speedManagementType") or instructions:
        category = "traffic_restriction"
    elif "useSnowChainsOrTyres" in winter:
        cause = metadata.get("datex_cause", {})
        category = ("snow" if "snowfall" in cause.get("poorEnvironmentType", [])
                    else "traffic_restriction")
    for value in speed:
        try:
            number = float(value)
            if not math.isfinite(number) or number < 10:
                issues.append("speed_value_unverified")
        except (ValueError, TypeError):
            issues.append("speed_value_unverified")
    def has_extended(node):
        """Detecta tipos extendidos sin inferir su significado."""
        return (node.get("name") == "vehicleType" and node.get("value") == "_extended"
                or any(has_extended(child) for child in node.get("children", [])))
    if any(has_extended(group) for group in groups):
        issues.append("vehicle_type_extended")
    return {"category": category, "quality_flags": sorted(set(issues))}


class Datex2Source(HttpSource):
    def parse(self, body: bytes) -> list[Event]:
        """Normaliza cada registro y conserva su situación padre explícita."""
        if b"<!DOCTYPE" in body.upper() or b"<!ENTITY" in body.upper():
            raise SourceError("XML con DTD o entidades no admitido")
        try:
            root = ET.fromstring(body)
        except ET.ParseError as exc:
            raise SourceError(f"XML DATEX II no válido: {exc}") from exc
        containers = descendants(root, ("situation",)) or [root]
        records: list[Event] = []
        for container in containers:
            situation_id = (
                clean_text(container.attrib.get("id"))
                if local_name(container.tag).casefold() == "situation" else ""
            )
            for index, record in enumerate(descendants(container, ("situationRecord",))):
                records.append(self._event(record, index, situation_id))
        return records

    def _event(self, record: ET.Element, index: int, situation_id: str = "") -> Event:
        """Normaliza un registro; añade metadatos sin alterar la lógica previa.

        index conserva la generación histórica de ID cuando no existe uno
        explícito; situation_id se usa exclusivamente como metadato.
        """
        source_id = clean_text(record.attrib.get("id") or record.attrib.get("versionedReference"))
        xsi_type = next(
            (value for key, value in record.attrib.items() if local_name(key) == "type"),
            "",
        )
        record_type = clean_text(xsi_type.rsplit(":", 1)[-1])
        semantic = " ".join(filter(None, (
            record_type,
            first_text(record, "causeType"),
            first_text(record, "accidentType"),
            first_text(record, "roadOrCarriagewayOrLaneManagementType"),
            first_text(record, "roadsideAssistanceType"),
            first_text(record, "vehicleObstructionType"),
            first_text(record, "generalObstructionType"),
            first_text(record, "poorEnvironmentType"),
            first_text(record, "abnormalTrafficType"),
        )))
        comment = first_text(record, "value", "comment")
        combined = fold_text(f"{semantic} {comment}")
        category = "other"
        for candidate, needles in CATEGORY_PATTERNS:
            if any(needle in combined for needle in needles):
                category = candidate
                break
        road = first_text(record, "roadNumber", "roadName")
        kilometre = first_float(record, "kilometrePoint", "kilometerPoint")
        started = first_text(record, "overallStartTime", "situationRecordCreationTime")
        if not source_id:
            basis = f"{record_type}|{road}|{kilometre}|{started}|{index}"
            source_id = hashlib.sha256(basis.encode()).hexdigest()[:20]
        severity_raw = fold_text(first_text(record, "severity", "impactOnTraffic"))
        severity = "high" if any(word in severity_raw for word in ("high", "highest", "severe")) else "medium"
        validity = fold_text(first_text(record, "validityStatus"))
        status = "active" if validity in ("", "active", "definedbyvaliditytime") else "resolved"
        return Event(
            event_id=f"{self.source_id}:{source_id}", source=self.source_id,
            source_event_id=source_id, category=category, verification="official",
            severity=severity, status=status, title=_title_for(category),
            description=comment or _humanize(semantic), road=road,
            kilometre=kilometre, municipality=first_text(record, "town", "municipality"),
            province=first_text(record, "province", "administrativeArea"),
            autonomous_region=first_text(record, "autonomousCommunity"),
            latitude=first_float(record, "latitude"), longitude=first_float(record, "longitude"),
            started_at=started, updated_at=first_text(record, "situationRecordVersionTime"),
            expected_end=first_text(record, "overallEndTime"),
            source_url=self.config.get("url", ""),
            metadata=_datex_metadata(record, record_type, situation_id),
        )


def _title_for(category: str) -> str:
    return {
        "traffic_collision": "Colisión de tráfico", "road_closed": "Carretera cortada",
        "lane_closed": "Carril cerrado", "traffic_obstruction": "Obstáculo en la vía",
        "wildfire": "Incendio próximo a la vía", "snow": "Nieve en la vía",
        "flood": "Inundación en la vía",
    }.get(category, "Incidencia de tráfico")


def _humanize(value: str) -> str:
    text = clean_text(value)
    if not text:
        return ""
    return clean_text("".join(
        f" {char.lower()}" if char.isupper() else char
        for char in text.replace("_", " ")
    )).capitalize()
