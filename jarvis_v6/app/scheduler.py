"""
app/scheduler.py — Agenda inteligente com rotinas automáticas
J.A.R.V.I.S. v5.0
"""

import threading
import time
import json
from datetime import datetime, timedelta
from app.config_loader import get
from app.logger import get_logger

log = get_logger("scheduler")
_thread = None
_reminders: list = []   # [{ts, message}]
_reminder_lock = threading.Lock()


# ── Rotinas da config ─────────────────────────────────────────────────────────

DAY_MAP = {"mon": 0, "tue": 1, "wed": 2, "thu": 3, "fri": 4, "sat": 5, "sun": 6}


def _should_run(routine: dict, now: datetime) -> bool:
    days = routine.get("days", ["mon", "tue", "wed", "thu", "fri", "sat", "sun"])
    day_nums = [DAY_MAP.get(d, -1) for d in days]
    if now.weekday() not in day_nums:
        return False
    t = routine.get("time", "00:00")
    try:
        h, m = map(int, t.split(":"))
        return now.hour == h and now.minute == m and now.second < 30
    except Exception:
        return False


def _execute_routine(routine: dict):
    action = routine.get("action", "speak")
    args = routine.get("args", "")
    name = routine.get("name", "rotina")
    log.info(f"⏰ Executando rotina: {name}")

    from app.bridge import add_log, push_event
    add_log("agenda", f"⏰ Rotina: {name}")

    if action == "speak":
        try:
            from app.voice import speak_async
            speak_async(args or name)
        except Exception as e:
            log.error(f"Speak falhou: {e}")

    elif action == "system_status":
        try:
            import psutil
            cpu = psutil.cpu_percent(interval=0.5)
            ram = psutil.virtual_memory().percent
            msg = f"Status: CPU {cpu:.0f}%, RAM {ram:.0f}%"
            from app.voice import speak_async
            speak_async(msg)
            push_event("system_status", {"cpu": cpu, "ram": ram})
        except Exception as e:
            log.error(f"system_status falhou: {e}")

    elif action == "open_app":
        try:
            from app.automation import open_application
            open_application(args)
        except Exception as e:
            log.error(f"open_app falhou: {e}")

    elif action == "chat":
        try:
            from app.assistant import process_message
            resp = process_message(args)
            from app.voice import speak_async
            speak_async(resp)
        except Exception as e:
            log.error(f"chat falhou: {e}")

    push_event("routine_ran", {"name": name, "action": action})


# ── Lembretes rápidos ─────────────────────────────────────────────────────────

def add_reminder(message: str, in_seconds: int = 60) -> str:
    ts = datetime.now().timestamp() + in_seconds
    with _reminder_lock:
        _reminders.append({"ts": ts, "message": message})
    due = datetime.fromtimestamp(ts).strftime("%H:%M:%S")
    log.info(f"Lembrete adicionado: '{message}' às {due}")
    return f"Lembrete definido para {due}."


def list_reminders() -> list:
    now = datetime.now().timestamp()
    with _reminder_lock:
        return [r for r in _reminders if r["ts"] > now]


def _check_reminders(now_ts: float):
    with _reminder_lock:
        due = [r for r in _reminders if r["ts"] <= now_ts]
        for r in due:
            _reminders.remove(r)

    for r in due:
        msg = r["message"]
        log.info(f"🔔 Lembrete: {msg}")
        from app.bridge import add_log, push_event
        add_log("lembrete", f"🔔 {msg}")
        push_event("reminder", {"message": msg})
        try:
            from app.voice import speak_async
            speak_async(f"Lembrete, senhor: {msg}")
        except Exception:
            pass


# ── Loop principal ────────────────────────────────────────────────────────────

def start():
    global _thread
    if not get("scheduler", "enabled", True):
        log.info("Scheduler desabilitado na config.")
        return
    if _thread and _thread.is_alive():
        return

    def _loop():
        last_minute = -1
        routines = get("scheduler", "routines", [])
        log.info(f"⏰ Scheduler iniciado com {len(routines)} rotina(s).")
        while True:
            try:
                now = datetime.now()
                _check_reminders(now.timestamp())
                if now.minute != last_minute:
                    last_minute = now.minute
                    for r in routines:
                        if _should_run(r, now):
                            threading.Thread(
                                target=_execute_routine, args=(r,), daemon=True
                            ).start()
            except Exception as e:
                log.error(f"Erro no scheduler: {e}")
            time.sleep(5)

    _thread = threading.Thread(target=_loop, daemon=True, name="Scheduler")
    _thread.start()


def get_status() -> dict:
    routines = get("scheduler", "routines", [])
    return {
        "enabled": get("scheduler", "enabled", True),
        "routines": routines,
        "pending_reminders": list_reminders(),
    }
