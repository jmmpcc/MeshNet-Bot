"""Regresión de extracción DATEX II; no usa red, Docker ni datos productivos."""

import json
import sys
import unittest
from pathlib import Path
from xml.sax.saxutils import escape

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from emergencias.config import DEFAULT_CONFIG
from emergencias.models import Event
from emergencias.sources.base import SourceError
from emergencias.sources.datex2 import Datex2Source


# Reproducción mínima del XML observado en EMERG-DGT-02C (no es la caché real).
# Conserva los 5 registros, sus tipos, situación, tramo, vehículos y medidas.
def record(record_id, record_type, vehicle, restriction):
    """Genera un registro de la situación auditada con su medida original."""
    return f"""
    <sit:situationRecord xsi:type="sit:{record_type}" id="{record_id}" version="1">
      <sit:situationRecordCreationTime>2026-12-20T15:57:30.000+01:00</sit:situationRecordCreationTime>
      <sit:situationRecordVersionTime>2026-12-20T15:57:30.000+01:00</sit:situationRecordVersionTime>
      <sit:severity>high</sit:severity>
      <sit:validity><sit:validityStatus>active</sit:validityStatus>
        <sit:overallStartTime>2026-12-20T15:57:30.000+01:00</sit:overallStartTime>
      </sit:validity>
      <sit:cause><sit:causeType>poorEnvironment</sit:causeType>
        <sit:poorEnvironmentType>snowfall</sit:poorEnvironmentType>
      </sit:cause>
      <sit:locationReference xsi:type="loc:SingleRoadLinearLocation">
        <loc:supplementaryPositionalDescription>
          <loc:carriageway><loc:carriageway>unspecifiedCarriageway</loc:carriageway>
            <loc:lane><loc:laneUsage>allLanesCompleteCarriageway</loc:laneUsage></loc:lane>
          </loc:carriageway>
          <loc:roadInformation><loc:roadName>N-260</loc:roadName></loc:roadInformation>
        </loc:supplementaryPositionalDescription>
        <loc:tpegLinearLocation>
          <loc:tpegDirection>unknown</loc:tpegDirection>
          <loc:tpegLinearLocationType>segment</loc:tpegLinearLocationType>
          <loc:to><loc:pointCoordinates><loc:latitude>42.480114</loc:latitude>
            <loc:longitude>-0.27371246</loc:longitude></loc:pointCoordinates>
            <loc:extendedTpegNonJunctionPoint><loc:autonomousCommunity>Aragón</loc:autonomousCommunity>
              <loc:kilometerPoint>480.0</loc:kilometerPoint>
              <loc:municipality>Yebra de Basa</loc:municipality><loc:province>Huesca</loc:province>
            </loc:extendedTpegNonJunctionPoint>
          </loc:to>
          <loc:from><loc:pointCoordinates><loc:latitude>42.482494</loc:latitude>
            <loc:longitude>-0.16962625</loc:longitude></loc:pointCoordinates>
            <loc:extendedTpegNonJunctionPoint><loc:autonomousCommunity>Aragón</loc:autonomousCommunity>
              <loc:kilometerPoint>470.0</loc:kilometerPoint>
              <loc:municipality>Fiscal</loc:municipality><loc:province>Huesca</loc:province>
            </loc:extendedTpegNonJunctionPoint>
          </loc:from>
          <loc:extendedTpegLinearLocation><loc:tpegDirectionRoad>both</loc:tpegDirectionRoad></loc:extendedTpegLinearLocation>
        </loc:tpegLinearLocation>
      </sit:locationReference>
      <sit:complianceOption>mandatory</sit:complianceOption>
      <sit:forVehiclesWithCharacteristicsOf><sit:vehicleType>{escape(vehicle)}</sit:vehicleType></sit:forVehiclesWithCharacteristicsOf>
      {restriction}
    </sit:situationRecord>
    """


def audited_xml():
    """Construye la situación real reconstruida, en el orden de la auditoría."""
    lane = "<sit:roadOrCarriagewayOrLaneManagementType>doNotUseSpecifiedLanesOrCarriageways</sit:roadOrCarriagewayOrLaneManagementType>"
    records = [
        record("31142532", "WinterDrivingManagement", "anyVehicle",
               "<sit:winterEquipmentManagementType>useSnowChainsOrTyres</sit:winterEquipmentManagementType>"),
        record("31142531", "RoadOrCarriagewayOrLaneManagement", "bus", lane),
        record("31142534", "GeneralInstructionOrMessageToRoadUsers", "anyVehicle",
               "<sit:generalInstructionToRoadUsersType>noOvertaking</sit:generalInstructionToRoadUsersType>"),
        record("31142530", "RoadOrCarriagewayOrLaneManagement", "heavyVehicle", lane),
        record("31142533", "SpeedManagement", "anyVehicle",
               "<sit:speedManagementType>speedRestrictionInOperation</sit:speedManagementType>"
               "<sit:temporarySpeedLimit>30.0</sit:temporarySpeedLimit>"),
    ]
    return (
        '<payload xmlns:sit="urn:sit" xmlns:loc="urn:loc" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        '<sit:situation id="26659110">' + "".join(records) + '</sit:situation></payload>'
    ).encode()


class DatexMetadataTests(unittest.TestCase):
    def setUp(self):
        self.source = Datex2Source("dgt_datex", {}, DEFAULT_CONFIG)
        self.events = self.source.parse(audited_xml())
        self.by_id = {event.source_event_id: event for event in self.events}

    def test_same_situation_and_original_ids(self):
        self.assertEqual(len(self.events), 5)
        self.assertEqual(set(self.by_id), {str(i) for i in range(31142530, 31142535)})
        for event in self.events:
            self.assertEqual(event.event_id, f"dgt_datex:{event.source_event_id}")
            self.assertEqual(event.metadata["datex_situation_id"], "26659110")
            self.assertEqual(event.metadata["datex_record_version"], "1")

    def test_complete_segment_and_direction(self):
        for event in self.events:
            loc = event.metadata["datex_locations"][0]
            self.assertEqual(loc["roads"], ["N-260"])
            self.assertEqual(loc["road_directions"], ["both"])
            self.assertEqual(loc["tpeg_directions"], ["unknown"])
            self.assertEqual(loc["lane_usages"], ["allLanesCompleteCarriageway"])
            self.assertEqual(loc["carriageways"], ["unspecifiedCarriageway"])
            seg = loc["segments"][0]
            self.assertEqual(seg["from"][0]["kilometre"], 470)
            self.assertEqual(seg["from"][0]["municipality"], "Fiscal")
            self.assertEqual(seg["to"][0]["kilometre"], 480)
            self.assertEqual(seg["to"][0]["municipality"], "Yebra de Basa")
            self.assertEqual(seg["from"][0]["longitude"], -0.16962625)
            self.assertEqual(seg["to"][0]["latitude"], 42.480114)

    def test_vehicle_conditions_are_not_collapsed(self):
        for id_, vehicle in (("31142530", "heavyVehicle"), ("31142531", "bus")):
            metadata = self.by_id[id_].metadata
            self.assertEqual(metadata["datex_vehicle_conditions"][0]["children"],
                             [{"name": "vehicleType", "value": vehicle}])
            self.assertEqual(metadata["datex_restrictions"]["roadOrCarriagewayOrLaneManagementType"],
                             ["doNotUseSpecifiedLanesOrCarriageways"])

    def test_winter_equipment(self):
        self.assertEqual(self.by_id["31142532"].metadata["datex_restrictions"]["winterEquipmentManagementType"],
                         ["useSnowChainsOrTyres"])

    def test_speed_and_no_overtaking(self):
        self.assertEqual(self.by_id["31142533"].metadata["datex_restrictions"]["temporarySpeedLimit"], ["30.0"])
        self.assertEqual(self.by_id["31142533"].metadata["datex_restrictions"]["speedManagementType"],
                         ["speedRestrictionInOperation"])
        self.assertEqual(self.by_id["31142534"].metadata["datex_restrictions"]["generalInstructionToRoadUsersType"],
                         ["noOvertaking"])
        for event in self.events:
            self.assertEqual(event.metadata["datex_restrictions"]["complianceOption"], ["mandatory"])
            self.assertEqual(event.metadata["datex_cause"]["poorEnvironmentType"], ["snowfall"])

    def test_production_hashes_and_categories_are_unchanged(self):
        # Huellas raw_hash obtenidas directamente de current.json en DGT-02B.
        expected = {
            "31142530": "9d66fc62331f5284a86d197b8d3958f5455cca2b669dd5e311162c2a27ebc720",
            "31142531": "9d66fc62331f5284a86d197b8d3958f5455cca2b669dd5e311162c2a27ebc720",
            "31142532": "8404c6cabb485e02c8fea8ceb59335f38cbca4edb25ac8e53f91bbe48b4e0cc8",
            "31142533": "f4983da44517a433794d53fe09ac1b637fce11e6a497975aa8df32f3519b1edb",
            "31142534": "9a9e528d2710418619d70eecc584c784047e9c711edf0b529c8ea3e75dbc8769",
        }
        for id_, event in self.by_id.items():
            self.assertEqual(event.raw_hash, expected[id_])
            self.assertEqual(event.category, "lane_closed" if id_ in {"31142530", "31142531"} else "snow")
            self.assertEqual(event.kilometre, 480.0)
            self.assertEqual(event.severity, "high")

    def test_serialization_roundtrip(self):
        for event in self.events:
            loaded = Event.from_dict(json.loads(json.dumps(event.to_dict(), allow_nan=False)))
            self.assertEqual(loaded.to_dict(), event.to_dict())

    def test_missing_fields_do_not_invent_values(self):
        event = self.source.parse(b'<payload id="not-a-situation"><situationRecord id="1"/></payload>')[0]
        self.assertEqual(event.metadata, {"datex_record_type": ""})
        self.assertIsNone(event.kilometre)

    def test_distinct_situations_remain_distinct(self):
        events = self.source.parse(b'<root><situation id="A"><situationRecord id="1"/></situation>'
                                   b'<situation id="B"><situationRecord id="2"/></situation></root>')
        self.assertEqual([event.metadata["datex_situation_id"] for event in events], ["A", "B"])

    def test_multiple_locations_and_vehicle_groups(self):
        xml = b"""<root><situation id="A"><situationRecord id="1">
          <locationReference><tpegLinearLocation><from><kilometerPoint>10</kilometerPoint></from>
            <to><kilometerPoint>20</kilometerPoint></to></tpegLinearLocation></locationReference>
          <locationReference><tpegLinearLocation><from><kilometerPoint>30</kilometerPoint></from>
            <to><kilometerPoint>40</kilometerPoint></to></tpegLinearLocation></locationReference>
          <forVehiclesWithCharacteristicsOf><vehicleType>bus</vehicleType></forVehiclesWithCharacteristicsOf>
          <forVehiclesWithCharacteristicsOf><vehicleType>heavyVehicle</vehicleType>
            <grossWeightCharacteristic><grossVehicleWeight>7.5</grossVehicleWeight></grossWeightCharacteristic>
          </forVehiclesWithCharacteristicsOf>
        </situationRecord></situation></root>"""
        metadata = self.source.parse(xml)[0].metadata
        self.assertEqual([loc["segments"][0]["from"][0]["kilometre"] for loc in metadata["datex_locations"]], [10, 30])
        self.assertEqual(len(metadata["datex_vehicle_conditions"]), 2)
        self.assertEqual(metadata["datex_vehicle_conditions"][1]["children"][1]["children"][0]["value"], "7.5")

    def test_invalid_xml_is_rejected(self):
        for xml in (b"<broken>", b'<!DOCTYPE x [<!ENTITY x "x">]><x>&x;</x>'):
            with self.assertRaises(SourceError):
                self.source.parse(xml)


if __name__ == "__main__":
    unittest.main()
