"""Contratos aislados del catalogo MeshCore para Farmacias."""

import ast
import re
import unicodedata
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

SOURCE = (
    ROOT / "source" / "Meshtastic_Broker.py"
).read_text(encoding="utf-8")

TREE = ast.parse(SOURCE)

NAMES = {
    "_norm_text",
    "_meshcore_alias_key",
    "_farmacias_contact_prefix",
    "_meshcore_remember_contact",
    "_meshcore_remember_contact_payload",
}

FUNCTIONS = [
    node for node in ast.walk(TREE)
    if isinstance(node, ast.FunctionDef)
    and node.name in NAMES
]

assert len(FUNCTIONS) == len(NAMES)

MODULE = ast.fix_missing_locations(
    ast.Module(body=FUNCTIONS, type_ignores=[])
)

NS = {
    "re": re,
    "unicodedata": unicodedata,
}

exec(compile(MODULE, "<synthetic-broker>", "exec"), NS)


class SyntheticBroker:

    _farmacias_contact_prefix = NS[
        "_farmacias_contact_prefix"
    ]

    _meshcore_remember_contact = NS[
        "_meshcore_remember_contact"
    ]

    _meshcore_remember_contact_payload = NS[
        "_meshcore_remember_contact_payload"
    ]

    def __init__(self):
        self.contact_aliases = {}
        self._mc_contacts_cache = {}
        self._mc_path_prefix_cache = {}
        self._mc_observed_dm_prefixes_by_alias = {}


KEY_A = "ab" * 32
KEY_B = "cd" * 32

PREFIX_A = KEY_A[:12]
PREFIX_B = KEY_B[:12]


class FarmaciasContactCatalogTests(unittest.TestCase):

    def setUp(self):
        self.broker = SyntheticBroker()

    def remember(self, key, name):
        self.broker._meshcore_remember_contact_payload({
            key: {"name": name},
        })

    def resolve(self, alias="NODE-A"):
        return self.broker._farmacias_contact_prefix(alias)

    def test_existing_contact(self):
        self.remember(KEY_A, "NODE-A")
        self.assertEqual(self.resolve(), PREFIX_A)

    def test_new_contact_from_sdk_index(self):
        self.assertEqual(self.resolve(), "")
        self.remember(KEY_A, "NODE-A")
        self.assertEqual(self.resolve(), PREFIX_A)

    def test_unknown_contact(self):
        self.assertEqual(self.resolve(), "")

    def test_duplicate_alias(self):
        self.remember(KEY_A, "NODE-A")
        self.remember(KEY_B, "NODE-A")
        self.assertEqual(self.resolve(), "")

    def test_configured_contact(self):
        self.broker.contact_aliases = {
            PREFIX_A: "NODE-A",
        }
        self.assertEqual(self.resolve(), PREFIX_A)

    def test_observed_contact(self):
        self.broker._mc_observed_dm_prefixes_by_alias = {
            NS["_meshcore_alias_key"]("NODE-A"): {
                PREFIX_A,
            },
        }
        self.assertEqual(self.resolve(), PREFIX_A)

    def test_configured_catalog_conflict(self):
        self.remember(KEY_A, "NODE-A")
        self.broker.contact_aliases = {
            PREFIX_B: "NODE-A",
        }
        self.assertEqual(self.resolve(), "")

    def test_observed_catalog_conflict(self):
        self.remember(KEY_A, "NODE-A")
        self.broker._mc_observed_dm_prefixes_by_alias = {
            NS["_meshcore_alias_key"]("NODE-A"): {
                PREFIX_B,
            },
        }
        self.assertEqual(self.resolve(), "")

    def test_all_sources_agree(self):
        self.remember(KEY_A, "NODE-A")
        self.broker.contact_aliases = {
            PREFIX_A: "NODE-A",
        }
        self.broker._mc_observed_dm_prefixes_by_alias = {
            NS["_meshcore_alias_key"]("NODE-A"): {
                PREFIX_A,
            },
        }
        self.assertEqual(self.resolve(), PREFIX_A)

    def test_case_insensitive_alias(self):
        self.remember(KEY_A, "NODE-A")
        self.assertEqual(self.resolve("node-a"), PREFIX_A)

    def test_invalid_configured_prefix(self):
        self.broker.contact_aliases = {
            "invalid": "NODE-A",
        }
        self.assertEqual(self.resolve(), "")

    def test_collision_with_different_alias(self):
        self.remember(KEY_A, "NODE-A")

        other_key = PREFIX_A + "cd" * 26

        self.remember(other_key, "NODE-B")
        self.assertEqual(self.resolve(), "")

    def test_repeated_contact_update(self):
        for _ in range(3):
            self.remember(KEY_A, "NODE-A")

        self.assertEqual(self.resolve(), PREFIX_A)

    def test_empty_alias(self):
        self.assertEqual(self.resolve(""), "")



class FarmaciasContactPayloadTests(unittest.TestCase):

    def setUp(self):
        self.broker = SyntheticBroker()

    def remember(self, payload):
        self.broker._meshcore_remember_contact_payload(
            payload
        )

    def test_explicit_public_key(self):
        self.remember({
            "name": "NODE-A",
            "public_key": KEY_A,
        })
        self.assertIn(
            KEY_A, self.broker._mc_contacts_cache
        )

    def test_sdk_dictionary_key(self):
        self.remember({
            KEY_A: {"name": "NODE-A"},
        })
        self.assertIn(
            KEY_A, self.broker._mc_contacts_cache
        )

    def test_dm_prefix_indexed(self):
        self.remember({
            KEY_A: {"name": "NODE-A"},
        })
        self.assertIn(
            PREFIX_A, self.broker._mc_contacts_cache
        )

    def test_matching_explicit_key_preserved(self):

        engine = SyntheticBroker()

        key = "ab" * 32

        engine._meshcore_remember_contact_payload({
            key: {
                "name": "NODE-A",
                "public_key": key,
            }
        })

        self.assertIn(
            key,
            engine._mc_contacts_cache,
        )

        self.assertEqual(
            engine._farmacias_contact_prefix("NODE-A"),
            key[:12],
        )

    def test_multiple_contacts(self):
        self.remember({
            KEY_A: {"name": "NODE-A"},
            KEY_B: {"name": "NODE-B"},
        })
        self.assertIn(
            KEY_A, self.broker._mc_contacts_cache
        )
        self.assertIn(
            KEY_B, self.broker._mc_contacts_cache
        )

    def test_list_payload(self):
        self.remember([
            {"name": "NODE-A", "public_key": KEY_A},
            {"name": "NODE-B", "public_key": KEY_B},
        ])
        self.assertIn(
            KEY_A, self.broker._mc_contacts_cache
        )
        self.assertIn(
            KEY_B, self.broker._mc_contacts_cache
        )

    def test_empty_payload(self):
        self.remember({})
        self.assertFalse(
            self.broker._mc_contacts_cache
        )

    def test_null_payload(self):
        self.remember(None)
        self.assertFalse(
            self.broker._mc_contacts_cache
        )

    def test_invalid_dictionary_key(self):
        self.remember({
            "invalid-key": {"name": "NODE-A"},
        })
        self.assertFalse(
            self.broker._mc_contacts_cache
        )

    def test_explicit_prefix_preserved(self):
        self.remember({
            "name": "NODE-A",
            "pubkey_prefix": PREFIX_A,
        })
        self.assertIn(
            PREFIX_A, self.broker._mc_contacts_cache
        )

    def test_repeated_update(self):
        for _ in range(3):
            self.remember({
                KEY_A: {"name": "NODE-A"},
            })
        self.assertEqual(
            self.broker._mc_contacts_cache[
                KEY_A
            ]["name"],
            "NODE-A",
        )




class FarmaciasSecurityEdgeTests(unittest.TestCase):

    def known_contact(self):

        engine = SyntheticBroker()

        key = "ab" * 32

        engine._meshcore_remember_contact({
            "name": "NODE-A",
            "public_key": key,
        })

        return engine, key

    def test_equivalent_prefixes_6_12(self):

        engine, key = self.known_contact()

        engine.contact_aliases = {
            key[:6]: "NODE-A",
        }

        self.assertEqual(
            engine._farmacias_contact_prefix("NODE-A"),
            key[:12],
        )

    def test_equivalent_prefixes_12_16(self):

        engine, key = self.known_contact()

        engine.contact_aliases = {
            key[:16]: "NODE-A",
        }

        self.assertEqual(
            engine._farmacias_contact_prefix("NODE-A"),
            key[:16],
        )

    def test_equivalent_without_full_identity(self):

        engine = SyntheticBroker()

        key = "ab" * 32

        engine.contact_aliases = {
            key[:6]: "NODE-A",
            key[:12]: "NODE-A",
        }

        self.assertEqual(
            engine._farmacias_contact_prefix("NODE-A"),
            "",
        )

    def test_conflicting_sdk_index(self):

        engine = SyntheticBroker()

        key_a = "ab" * 32
        key_b = "cd" * 32

        engine._meshcore_remember_contact_payload({
            key_a: {
                "name": "NODE-A",
                "public_key": key_b,
            }
        })

        self.assertFalse(
            engine._mc_contacts_cache
        )

        self.assertEqual(
            engine._farmacias_contact_prefix("NODE-A"),
            "",
        )

    def test_conflicting_declared_keys(self):

        engine = SyntheticBroker()

        key_a = "ab" * 32
        key_b = "cd" * 32

        engine._meshcore_remember_contact_payload({
            key_a: {
                "name": "NODE-A",
                "public_key": key_a,
                "pubkey": key_b,
            }
        })

        self.assertFalse(
            engine._mc_contacts_cache
        )

        self.assertEqual(
            engine._farmacias_contact_prefix("NODE-A"),
            "",
        )


if __name__ == "__main__":
    unittest.main()
