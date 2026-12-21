"""Pruebas aisladas del clasificador; sin red ni escrituras productivas."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from emergencias.sources.datex2 import classify_datex_measure


class DatexClassificationTests(unittest.TestCase):
    def verify(self, category, restrictions, vehicle="anyVehicle", cause=None,
               extra=None, flags=(), legacy="other"):
        """Construye metadatos y comprueba resultado e inmutabilidad."""
        children = [{"name": "vehicleType", "value": vehicle}]
        if extra:
            children.append(extra)
        metadata = {
            "datex_restrictions": restrictions,
            "datex_vehicle_conditions": [
                {"name": "forVehiclesWithCharacteristicsOf", "children": children}
            ],
            "datex_cause": {"poorEnvironmentType": [cause] if cause else []},
        }
        original = copy.deepcopy(metadata)
        self.assertEqual(classify_datex_measure(metadata, legacy),
                         {"category": category, "quality_flags": sorted(flags)})
        self.assertEqual(metadata, original)

    def test_management_codes(self):
        """Distingue cierres y restricciones mediante códigos explícitos."""
        cases = {
            "roadClosed": "road_closed",
            "carriagewayClosures": "lane_closed",
            "laneClosures": "lane_closed",
            "singleAlternateLineTraffic": "traffic_restriction",
            "doNotUseSpecifiedLanesOrCarriageways": "traffic_restriction",
            "narrowLanes": "traffic_restriction",
            "newRoadworksLayout": "traffic_restriction",
            "intermittentShortTermClosures": "traffic_restriction",
            "useOfSpecifiedLanesOrCarriagewaysAllowed": "traffic_restriction",
            "lanesDeviated": "traffic_restriction",
            "weightRestrictionInOperation": "traffic_restriction",
            "other": "other",
            "unknownCode": "other",
        }
        for code, category in cases.items():
            with self.subTest(code=code):
                self.verify(category, {"roadOrCarriagewayOrLaneManagementType": [code]})

    def test_selective_closures(self):
        """No confunde una prohibición selectiva con un cierre universal."""
        for code in ("roadClosed", "laneClosures", "carriagewayClosures"):
            for vehicle in ("heavyVehicle", "bus"):
                with self.subTest(code=code, vehicle=vehicle):
                    self.verify("traffic_restriction",
                                {"roadOrCarriagewayOrLaneManagementType": [code]},
                                vehicle=vehicle)

    def test_dimension(self):
        self.verify("traffic_restriction",
                    {"roadOrCarriagewayOrLaneManagementType": ["laneClosures"]},
                    extra={"name": "lengthCharacteristic", "children": [
                        {"name": "comparisonOperator", "value": "greaterThan"},
                        {"name": "vehicleLength", "value": "10.0"}]})

    def test_weight_with_other(self):
        self.verify("traffic_restriction",
                    {"roadOrCarriagewayOrLaneManagementType":
                     ["other", "weightRestrictionInOperation"]})

    def test_speed(self):
        for value in ("30.0", "1.0", "2.0", "3.0", "4.0", "NaN", "inf", "abc"):
            with self.subTest(value=value):
                self.verify("traffic_restriction",
                            {"temporarySpeedLimit": [value],
                             "speedManagementType": ["speedRestrictionInOperation"]},
                            flags=() if value == "30.0" else ("speed_value_unverified",))

    def test_instructions(self):
        for code in ("noOvertaking", "driveCarefully"):
            with self.subTest(code=code):
                self.verify("traffic_restriction",
                            {"generalInstructionToRoadUsersType": [code]})

    def test_winter(self):
        for cause, category in (("snowfall", "snow"), (None, "traffic_restriction")):
            with self.subTest(cause=cause):
                self.verify(category, {"winterEquipmentManagementType":
                                       ["useSnowChainsOrTyres"]}, cause=cause)

    def test_extended(self):
        for code, category in (
            ("useOfSpecifiedLanesOrCarriagewaysAllowed", "traffic_restriction"),
            ("useOfSpecifiedLanesOrCarriageways", "other"),
            ("doNotUseSpecifiedLanesOrCarriageways", "traffic_restriction"),
        ):
            with self.subTest(code=code):
                self.verify(category, {"roadOrCarriagewayOrLaneManagementType": [code]},
                            vehicle="_extended", flags=("vehicle_type_extended",))

    def test_legacy_fallback(self):
        """Sin medidas reconocidas conserva la categoría anterior."""
        for category in ("traffic_collision", "wildfire", "snow", "other"):
            with self.subTest(category=category):
                self.verify(category, {}, legacy=category)


if __name__ == "__main__":
    unittest.main()
