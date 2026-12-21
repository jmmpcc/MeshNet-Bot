"""EMERG-DGT-11: real temporary JSON files, isolated API and Docker delegation."""
import copy
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tools.ControlPanel import web_admin
from tools.ControlPanel.datex_grouping_control import grouping_status


@pytest.fixture
def setup(tmp_path, monkeypatch):
    cfg = tmp_path / "config.json"
    initial = {"notifications": {"enabled": True, "incremental": {
        "datex_grouping_shadow": True, "max_pending": 73}, "broker": {"host": "private"}},
        "sources": {"dgt_datex": {"enabled": True}}, "custom": {"untouched": [1, 2]}}
    cfg.write_text(json.dumps(initial))
    state = tmp_path / "state.json"
    state.write_text(json.dumps({"notifications": {
        "incremental": {"pending": [{"event_id": "old"}]},
        "datex_grouping_shadow": {"observed": {"shadow": {}}},
        "datex_grouping_active": {"schema": 1, "initialized": True,
            "observed": {"g1": {"event_ids": ["one", "two"]},
                         "g2": {"event_ids": ["two", "three"]}},
            "delivered": {"g1": {}}, "pending": {"g2": {}}, "suspended": {"g3": {}}}},
        "sources": {"dgt_datex": {"last_success": "2026-12-20T08:00:00Z"}}}))
    history = tmp_path / "history.jsonl"
    history.write_text('{"untouched":true}\n')
    monkeypatch.setattr(web_admin, "EMERGENCIAS_CONFIG_FILE", cfg)
    monkeypatch.setattr(web_admin, "EMERGENCIAS_DOCKER_MODE", False)
    registry = web_admin.ToolRegistry(tmp_path / "panel.json", (
        web_admin.ToolDefinition("emergencias_guardia", "Emergencias", "", "http://localhost:8789"),))
    registry.set_enabled("emergencias_guardia", True)
    return cfg, initial, state, history, registry


def test_activate_disable_and_persist_without_touching_state(setup):
    cfg, initial, state, history, registry = setup
    before = state.read_bytes(), history.read_bytes()
    client = TestClient(web_admin.create_app(registry))
    endpoint = "/api/emergencias/datex-grouping"
    assert client.get(endpoint).json()["enabled"] is False
    for enabled in (True, False, True):
        response = client.put(endpoint, json={"enabled": enabled})
        assert response.status_code == 200
        assert response.json()["enabled"] is enabled
        assert response.json()["restart_required"] is False
        expected = copy.deepcopy(initial)
        expected["notifications"]["incremental"]["datex_grouping_enabled"] = enabled
        assert json.loads(cfg.read_text()) == expected
        assert TestClient(web_admin.create_app(registry)).get(endpoint).json()["enabled"] is enabled
        assert (state.read_bytes(), history.read_bytes()) == before
        assert cfg.stat().st_mode & 0o777 == 0o600
    before_idempotent = cfg.stat().st_ino
    assert client.put(endpoint, json={"enabled": True}).status_code == 200
    assert cfg.stat().st_ino == before_idempotent


def test_stats_actual_active_only_and_no_secret(setup):
    cfg, _, _, _, registry = setup
    data = TestClient(web_admin.create_app(registry)).get("/api/emergencias/datex-grouping").json()
    assert data["stats_status"] == "available"
    assert data["stats"] == {"initialized": True, "observed_groups": 2, "observed_members": 3,
                             "delivered_snapshots": 1, "pending_groups": 1, "suspended_groups": 1}
    assert data["last_dgt_success"] == "2026-12-20T08:00:00Z"
    assert "private" not in json.dumps(data)


@pytest.mark.parametrize("value", ["false", 1, 0, None, {}])
def test_reject_non_boolean(setup, value):
    cfg, _, _, _, registry = setup
    before = cfg.read_bytes()
    response = TestClient(web_admin.create_app(registry)).put(
        "/api/emergencias/datex-grouping", json={"enabled": value})
    assert response.status_code == 422
    assert cfg.read_bytes() == before


def test_requires_authentication_and_enabled_tool(setup):
    cfg, _, _, _, registry = setup
    client = TestClient(web_admin.create_app(registry, auth_token="private-token"))
    endpoint = "/api/emergencias/datex-grouping"
    assert client.get(endpoint).status_code == 401
    assert client.put(endpoint, json={"enabled": True}).status_code == 401
    registry.set_enabled("emergencias_guardia", False)
    assert client.get(endpoint, auth=("admin", "private-token")).status_code == 409
    assert client.put(endpoint, auth=("admin", "private-token"), json={"enabled": True}).status_code == 409


def test_missing_invalid_and_unsupported_state(setup):
    cfg, _, state, _, _ = setup
    state.unlink()
    assert grouping_status(cfg)["stats_status"] == "unavailable"
    state.write_text("{}")
    assert grouping_status(cfg)["stats_status"] == "not_initialized"
    state.write_text('{"notifications":{"datex_grouping_active":{"schema":99}}}')
    assert grouping_status(cfg)["stats"] is None
    state.write_text("invalid json")
    assert grouping_status(cfg, True)["enabled"] is True
    assert grouping_status(cfg)["stats"] is None


def test_bad_configuration_not_overwritten(setup):
    cfg, _, _, _, registry = setup
    cfg.write_text('{"notifications":null}')
    before = cfg.read_bytes()
    response = TestClient(web_admin.create_app(registry)).put(
        "/api/emergencias/datex-grouping", json={"enabled": True})
    assert response.status_code == 503
    assert cfg.read_bytes() == before


def test_docker_exec_runs_same_adapter_against_authoritative_config(setup, monkeypatch):
    cfg, _, state, _, registry = setup
    monkeypatch.setattr(web_admin, "EMERGENCIAS_DOCKER_MODE", True)
    monkeypatch.setattr(web_admin, "EMERGENCIAS_CONFIG_FILE", cfg.parent / "wrong.json")
    def execute(action):
        argv = action.argv
        assert argv[:2] == ("docker", "compose")
        assert argv[-4:-2] == ("python", "-c")
        env = dict(os.environ, EMERGENCIAS_DATA_DIR=str(cfg.parent),
                   EMERGENCIAS_CONFIG_FILE=str(cfg))
        completed = subprocess.run([sys.executable, "-c", argv[-2], argv[-1]],
                                   env=env, cwd=web_admin.REPO_DIR, capture_output=True, text=True, check=True)
        return {"ok": True, "data": json.loads(completed.stdout)}
    monkeypatch.setattr(web_admin, "execute_action", execute)
    client = TestClient(web_admin.create_app(registry))
    assert client.put("/api/emergencias/datex-grouping", json={"enabled": True}).json()["enabled"] is True
    assert client.get("/api/emergencias/datex-grouping").json()["stats"]["pending_groups"] == 1
    assert not (cfg.parent / "wrong.json").exists()


def test_docker_failure_is_not_reported_as_disabled(setup, monkeypatch):
    _, _, _, _, registry = setup
    monkeypatch.setattr(web_admin, "EMERGENCIAS_DOCKER_MODE", True)
    monkeypatch.setattr(web_admin, "execute_action", lambda action: {"ok": False, "data": None})
    assert TestClient(web_admin.create_app(registry)).get("/api/emergencias/datex-grouping").status_code == 503


def test_dashboard_has_new_section_and_keeps_existing_controls(setup):
    _, _, _, _, registry = setup
    html = TestClient(web_admin.create_app(registry)).get("/").text
    assert "Agrupación DGT" in html and "datex-save" in html
    assert html.index('id="tools"') < html.index('id="audit-section"')
    for identifier in ("audit-body", "auto-reply", "overview-emergencias_guardia", "maintenance-actions"):
        assert identifier in html


def test_dashboard_navigation_has_matching_controls_and_initial_visibility(setup):
    """Las tres secciones conservan sus IDs y sólo Aplicaciones es visible al inicio."""
    from html.parser import HTMLParser

    class NavigationParser(HTMLParser):
        def __init__(self):
            super().__init__()
            self.buttons = {}
            self.panels = {}

        def handle_starttag(self, tag, attrs):
            values = dict(attrs)
            if tag == "button" and "aria-controls" in values:
                self.buttons[values["aria-controls"]] = values
            if values.get("id") in ("tools", "auto-reply-section", "audit-section"):
                self.panels[values["id"]] = values

    _, _, _, _, registry = setup
    html = TestClient(web_admin.create_app(registry)).get("/").text
    parser = NavigationParser()
    parser.feed(html)
    for section in ("tools", "auto-reply-section", "audit-section"):
        button = parser.buttons[section]
        assert button["onclick"] == f"selectDashboardSection('{section}')"
        assert button["aria-pressed"] == str(section == "tools").lower()
        assert ("hidden" in parser.panels[section]) == (section != "tools")
    assert "function selectDashboardSection(id)" in html
    assert "main > [hidden]{display:none!important}" in html
