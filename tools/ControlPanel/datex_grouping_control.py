"""Administrative adapter for DATEX II; never invokes the notification engine.

The same small program runs on the host (systemd) or inside the existing API
container (Docker). Only aggregate counts and non-secret settings leave it.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from tools.emergencias_guardia.emergencias.config import atomic_write_json

FLAG = "datex_grouping_enabled"


def _object(value):
    """Reject malformed persisted structures instead of silently replacing them."""
    if not isinstance(value, dict):
        raise ValueError("Invalid JSON object")
    return value


def grouping_status(config_path: Path, enabled: bool | None = None, *,
                    state_path: Path | None = None) -> dict:
    """Read or change only the grouping flag and inspect the persisted active state.

    config_path is selected by the deployment, never by the browser. None is
    read-only; a bool changes the flag atomically without merging defaults or
    saving environment-specific broker settings. No state/history files are
    written. Missing or unreadable statistics are explicitly marked unavailable.
    """
    config = _object(json.loads(config_path.read_text(encoding="utf-8")))
    notifications = _object(config.get("notifications", {}))
    incremental = _object(notifications.get("incremental", {}))
    source_config = _object(_object(config.get("sources", {})).get("dgt_datex", {}))
    if enabled is not None:
        if type(enabled) is not bool:
            raise ValueError("Expected a boolean")
        if incremental.get(FLAG) is not enabled:
            config.setdefault("notifications", {}).setdefault("incremental", {})[FLAG] = enabled
            atomic_write_json(config_path, config)
        incremental = config["notifications"]["incremental"]
    result = {
        "enabled": incremental.get(FLAG) is True,
        "source_enabled": source_config.get("enabled") is True,
        "notifications_enabled": notifications.get("enabled") is True,
        "restart_required": False,
        "stats": None,
        "stats_status": "unavailable",
        "last_dgt_success": None,
    }
    try:
        state = _object(json.loads((state_path or config_path.parent / "state.json").read_text(encoding="utf-8")))
        source = _object(_object(state.get("sources", {})).get("dgt_datex", {}))
        last = source.get("last_success")
        result["last_dgt_success"] = last if isinstance(last, str) else None
        root = _object(state.get("notifications", {}))
        if "datex_grouping_active" not in root:
            result["stats_status"] = "not_initialized"
            return result
        active = _object(root["datex_grouping_active"])
        if active.get("schema") != 1:
            return result
        observed = _object(active["observed"])
        members = set()
        for group in observed.values():
            ids = _object(group)["event_ids"]
            if not isinstance(ids, list) or not all(isinstance(item, str) for item in ids):
                raise ValueError("Invalid member IDs")
            members.update(ids)
        result["stats"] = {
            "initialized": active.get("initialized") is True,
            "observed_groups": len(observed),
            "observed_members": len(members),
            "delivered_snapshots": len(_object(active["delivered"])),
            "pending_groups": len(_object(active["pending"])),
            "suspended_groups": len(_object(active.get("suspended", {}))),
        }
        result["stats_status"] = "available"
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return result


def main() -> None:
    """Fixed Docker entry point; accepts only status, enable or disable."""
    from tools.emergencias_guardia.emergencias.config import CONFIG_FILE, DATA_DIR
    mode = sys.argv[1]
    enabled = {"status": None, "enable": True, "disable": False}[mode]
    print(json.dumps(grouping_status(CONFIG_FILE, enabled, state_path=DATA_DIR / "state.json"), ensure_ascii=False))


if __name__ == "__main__":
    main()
