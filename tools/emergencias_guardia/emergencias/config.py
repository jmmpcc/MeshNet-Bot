from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from .models import VALID_CATEGORIES


APP_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.getenv("EMERGENCIAS_DATA_DIR", APP_DIR / "data")).resolve()
CONFIG_FILE = Path(os.getenv("EMERGENCIAS_CONFIG_FILE", DATA_DIR / "config.json")).resolve()

DEFAULT_CONFIG: dict[str, Any] = {
    "schema_version": 1,
    "api": {"host": "127.0.0.1", "port": 8789, "max_body_bytes": 65536},
    "fetch": {
        "timeout_seconds": 15,
        "max_response_bytes": 10_000_000,
        "resolve_after_missing_fetches": 2,
        "user_agent": "MeshNet-Emergencias/0.1",
    },
    "filters": {"minimum_severity": "low", "categories": sorted(VALID_CATEGORIES)},
    "areas": [],
    "notifications": {
        "enabled": False,
        "transport": "meshcore",
        "max_bytes": 140,
        "max_events_per_broadcast": 3,
        "inter_message_delay_seconds": 8,
        "allow_satellite_detection": False,
        "propagation_filter": {
            "minimum_severity": "low",
            "categories": sorted(VALID_CATEGORIES),
        },
        "incremental": {
            "batch_window_seconds": {
                "emergencias": 0,
                "servicios": 300,
                "meteo": 300,
            },
            "retry_base_seconds": 60,
            "retry_max_seconds": 3600,
            "max_pending": 200,
        },
        "broker": {"host": "127.0.0.1", "port": 8766, "timeout_seconds": 10},
        "routes": {
            "emergencias": {
                "meshcore_channel": -1,
                "meshtastic_channel": -1,
            },
            "servicios": {
                "meshcore_channel": -1,
                "meshtastic_channel": -1,
            },
            "meteo": {
                "meshcore_channel": -1,
                "meshtastic_channel": -1,
            },
        },
    },
    "sources": {
        "dgt_datex": {
            "type": "datex2", "enabled": False,
            "url": "https://nap.dgt.es/datex2/v3/dgt/SituationPublication/datex2_v37.xml",
            "verification": "official", "require_areas": True,
        },
        "municipal_json": {
            "type": "json", "enabled": False,
            "url": "https://www.zaragoza.es/sede/servicio/via-publica/incidencia.json?rows=1000&srsname=wgs84",
            "verification": "official", "default_province": "Zaragoza",
            "default_municipality": "Zaragoza",
            "records_path": "result",
            "mapping": {
                "description": "motivo",
                "category": "tipo.title",
                "road": "calle",
                "started_at": "inicio",
                "updated_at": "lastUpdated",
                "expected_end": "fin",
                "source_url": "uri",
            },
        },
        "ign_earthquakes": {
            "type": "rss", "enabled": False,
            "url": "https://www.ign.es/ign/RssTools/sismologia.xml",
            "profile": "ign_earthquakes", "verification": "official",
            "require_areas": True,
        },
        "nasa_firms": {
            "type": "firms", "enabled": False,
            "url_template": "https://firms.modaps.eosdis.nasa.gov/api/area/csv/{map_key}/{source}/{bbox}/{days}",
            "api_key_env": "FIRMS_MAP_KEY", "dataset": "VIIRS_SNPP_NRT",
            "bbox": [-9.4, 35.8, 4.4, 43.9], "days": 1,
            "verification": "satellite_detection", "require_areas": True,
            "incident_tracking_enabled": True,
            "incident_radius_km": 8.0,
            "incident_max_gap_hours": 24.0,
            "growth_frp_ratio": 0.25,
            "growth_frp_min_mw": 5.0,
            "growth_extent_ratio": 0.20,
            "growth_extent_min_km": 0.5,
        },
        "aemet_cap": {
            "type": "aemet_cap", "enabled": False,
            "url": "https://opendata.aemet.es/opendata/api/avisos_cap/ultimoelaborado/area/esp",
            "api_key_env": "AEMET_API_KEY", "verification": "official",
            "require_areas": True,
            "disabled_if_env_enabled": "AEMET_ALERTS_ENABLED",
            "disabled_if_env_default": True,
            "source_url": "https://www.aemet.es/es/eltiempo/prediccion/avisos",
        },
        "che_saih": {
            "type": "che_rss", "enabled": False,
            "url": "",
            "verification": "official", "require_areas": True,
            "operational": False,
            "disabled_reason": (
                "CHE/SAIH pendiente de endpoint público estructurado; "
                "la URL 'notas-de-prensa-rss' devuelve HTML y no se procesa por scraping"
            ),
            "reference_url": "https://cph.chebro.es/es/notas-de-prensa-rss",
        },
    },
}


def _merge(default: Any, supplied: Any) -> Any:
    if isinstance(default, dict) and isinstance(supplied, dict):
        return {key: _merge(value, supplied.get(key, value)) for key, value in default.items()} | {
            key: value for key, value in supplied.items() if key not in default
        }
    return supplied


def atomic_write_json(
    path: Path, data: Any, *, shared_data_dir: Path | None = None
) -> None:
    """Escribe JSON atomicamente; shared_data_dir identifica el directorio
    autorizado por el llamante cuando difiere de DATA_DIR (ControlPanel).
    Por defecto conserva el comportamiento de los recolectores.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2, sort_keys=True)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        # current.json, state.json y config.json se leen desde servicios del
        # host autorizados mediante el grupo del directorio compartido.
        # mkstemp crea ficheros 0600; ajustar ANTES de os.replace garantiza
        # permisos persistentes en cada escritura atomica, desde Docker o host.
        # Los demas ficheros permanecen privados (0600).
        if path.parent.resolve() == (shared_data_dir if shared_data_dir is not None else DATA_DIR).resolve() and path.name in {"current.json", "state.json", "config.json"}:
            directory_gid = path.parent.stat().st_gid
            if os.stat(temp_name).st_gid != directory_gid:
                os.chown(temp_name, -1, directory_gid)
            os.chmod(temp_name, 0o640)
        os.replace(temp_name, path)
    finally:
        try:
            os.unlink(temp_name)
        except FileNotFoundError:
            pass


def save_config(config: dict[str, Any]) -> None:
    """
    Guarda de forma segura la configuración completa de emergencias.

    Parámetros:
        config:
            Diccionario de configuración que se escribirá en CONFIG_FILE.

    Funcionamiento:
        Reutiliza atomic_write_json() para conservar la escritura atómica ya
        empleada por la aplicación. Esto evita dejar config.json parcialmente
        escrito si el proceso se interrumpe durante el guardado.

    Uso:
        save_config(config)
    """
    atomic_write_json(CONFIG_FILE, config)


def load_config(create: bool = True) -> dict[str, Any]:
    try:
        supplied = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        supplied = {}
    except (json.JSONDecodeError, OSError):
        supplied = {}
    config = _merge(DEFAULT_CONFIG, supplied)
    if create and not CONFIG_FILE.exists():
        # Persistir valores portables, antes del override exclusivo del proceso.
        atomic_write_json(CONFIG_FILE, config)
    # El host de control es propio del proceso: en Docker se alcanza el broker
    # mediante el nombre de servicio, mientras que las instalaciones systemd
    # mantienen el valor del config.json si la variable no está definida.
    # No se persiste esta adaptación para no alterar instalaciones legacy.
    broker_host = os.getenv("BROKER_CTRL_HOST", "").strip()
    if broker_host:
        config["notifications"]["broker"]["host"] = broker_host
    return config
