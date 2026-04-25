"""
app/gamer.py — Modo gamer automático com detecção de processos
J.A.R.V.I.S. v5.0
"""

import threading
import time
import psutil
from app.config_loader import get
from app.logger import get_logger

log = get_logger("gamer")
_gamer_active = False
_monitor_thread = None


def _get_known_games() -> list:
    return get("gamer_mode", "known_games", [
        "LeagueClient", "VALORANT", "csgo", "cs2",
        "RocketLeague", "Minecraft", "steam", "EpicGamesLauncher",
    ])


def is_game_running() -> bool:
    games = [g.lower() for g in _get_known_games()]
    try:
        for proc in psutil.process_iter(["name"]):
            name = (proc.info.get("name") or "").lower()
            if any(g in name for g in games):
                return True
    except Exception:
        pass
    return False


def activate_gamer_mode():
    global _gamer_active
    if _gamer_active:
        return
    _gamer_active = True
    log.info("🎮 Modo gamer ATIVADO")

    from app.bridge import add_log, push_event
    add_log("gamer", "🎮 Modo gamer ativado automaticamente.")
    push_event("gamer_mode", {"active": True})

    cfg = get("gamer_mode", "on_activate", {})
    from app.automation import close_application
    for app in cfg.get("close", []):
        try:
            close_application(app)
        except Exception:
            pass

    speak_msg = cfg.get("speak", "Modo gamer ativado. Boa sorte.")
    if speak_msg:
        try:
            from app.voice import speak_async
            speak_async(speak_msg)
        except Exception:
            pass


def deactivate_gamer_mode():
    global _gamer_active
    if not _gamer_active:
        return
    _gamer_active = False
    log.info("🎮 Modo gamer DESATIVADO")

    from app.bridge import add_log, push_event
    add_log("gamer", "🎮 Modo gamer desativado.")
    push_event("gamer_mode", {"active": False})

    cfg = get("gamer_mode", "on_deactivate", {})
    speak_msg = cfg.get("speak", "Jogo encerrado. Bem-vindo de volta.")
    if speak_msg:
        try:
            from app.voice import speak_async
            speak_async(speak_msg)
        except Exception:
            pass


def toggle_gamer_mode() -> str:
    global _gamer_active
    if _gamer_active:
        deactivate_gamer_mode()
        return "Modo gamer desativado."
    else:
        activate_gamer_mode()
        return "Modo gamer ativado."


def start_auto_detect():
    """Inicia detecção automática de jogos em background."""
    global _monitor_thread
    if not get("gamer_mode", "auto_detect", True):
        return
    if _monitor_thread and _monitor_thread.is_alive():
        return

    def _loop():
        prev = False
        while True:
            try:
                running = is_game_running()
                if running and not prev:
                    activate_gamer_mode()
                elif not running and prev:
                    deactivate_gamer_mode()
                prev = running
            except Exception as e:
                log.error(f"Erro na detecção de jogos: {e}")
            time.sleep(15)  # checa a cada 15s

    _monitor_thread = threading.Thread(target=_loop, daemon=True, name="GamerDetector")
    _monitor_thread.start()
    log.info("🎮 Detecção automática de jogos iniciada.")


def get_status() -> dict:
    return {
        "active": _gamer_active,
        "game_running": is_game_running(),
        "auto_detect": get("gamer_mode", "auto_detect", True),
        "known_games": _get_known_games(),
    }
