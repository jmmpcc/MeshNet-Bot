"""Regresión de autorizaciones secundarias sin transmitir ni escribir .env."""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from emergencias.models import Event
from emergencias.emergency_dispatcher import _secondary_category_allowed


class TrafficRestrictionAprsTests(unittest.TestCase):
    def test_authorizations(self):
        """Comprueba ambos transportes con variables ausentes, vacías y explícitas."""
        for key in ("EMERGENCIAS_APRSIS_CATEGORIES", "EMERGENCIAS_APRS_RF_CATEGORIES"):
            for raw, old_allowed, new_allowed in (
                (None, True, False),
                ("", False, False),
                ("wildfire", True, False),
                ("traffic_restriction", False, True),
                ("wildfire, traffic_restriction", True, True),
            ):
                with self.subTest(key=key, raw=raw), patch.dict(os.environ):
                    if raw is None:
                        os.environ.pop(key, None)
                    else:
                        os.environ[key] = raw
                    for category, expected in (("wildfire", old_allowed),
                                               ("traffic_restriction", new_allowed)):
                        event = Event("test:1", "test", "1", category, severity="high")
                        self.assertEqual(_secondary_category_allowed(key, event), expected)


if __name__ == "__main__":
    unittest.main()
