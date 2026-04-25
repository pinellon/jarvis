"""
app/config_loader.py — Carrega e fornece acesso à config central (config.yaml)
J.A.R.V.I.S. v5.0
"""

from pathlib import Path
import os

_config = None
_CONFIG_PATH = Path(__file__).parent.parent / "config.yaml"


def load_config() -> dict:
    global _config
    if _config is not None:
        return _config
    try:
        import yaml
        with open(_CONFIG_PATH, "r", encoding="utf-8") as f:
            _config = yaml.safe_load(f) or {}
    except ImportError:
        # fallback sem PyYAML
        _config = _default_config()
    except FileNotFoundError:
        _config = _default_config()
    return _config


def get(section: str, key: str = None, default=None):
    cfg = load_config()
    if key is None:
        return cfg.get(section, default)
    return cfg.get(section, {}).get(key, default)


def reload():
    global _config
    _config = None
    return load_config()


def _default_config() -> dict:
    return {
        "ai": {
            "model": "gpt-4o-mini",
            "model_vision": "gpt-4o",
            "model_tts": "tts-1",
            "tts_voice": "onyx",
            "max_tokens": 500,
            "temperature": 0.5,
            "history_limit": 20,
        },
        "voice": {
            "wake_words": ["jarvis", "j.a.r.v.i.s", "jarvs", "jarvi", "járvis"],
            "language": "pt-BR",
            "energy_threshold": 300,
            "pause_threshold": 0.8,
            "conversation_timeout": 30,
            "tts_max_chars": 500,
        },
        "security": {
            "confirm_destructive": True,
            "confirm_git_push": False,
            "confirm_profile_switch": False,
            "sensitive_commands": ["formatar", "deletar tudo", "rm -rf", "drop table"],
        },
        "monitor": {
            "interval_seconds": 30,
            "cpu_alert_threshold": 85,
            "ram_alert_threshold": 90,
            "disk_alert_threshold": 95,
        },
        "ui": {
            "width": 1400,
            "height": 860,
            "min_width": 1000,
            "min_height": 650,
            "log_max_entries": 300,
            "event_max_entries": 100,
        },
        "scheduler": {"enabled": True, "routines": []},
        "plugins": {"enabled": ["automation", "memory", "voice", "scheduler", "agent"], "disabled": []},
        "gamer_mode": {
            "auto_detect": True,
            "known_games": ["LeagueClient", "VALORANT", "csgo", "cs2", "RocketLeague",
                            "Minecraft", "steam", "EpicGamesLauncher"],
            "on_activate": {"close": ["chrome", "vscode", "telegram"], "speak": "Modo gamer ativado."},
            "on_deactivate": {"speak": "Jogo encerrado. Bem-vindo de volta."},
        },
        "logging": {
            "level": "INFO",
            "file_enabled": True,
            "file_path": "logs/jarvis.log",
            "max_file_mb": 10,
            "backup_count": 3,
        },
    }
