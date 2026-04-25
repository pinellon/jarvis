"""
app/bridge.py — Ponte Python ↔ JavaScript (v6.0)
J.A.R.V.I.S. v6.0
"""

import os
import json
import time
import threading
import subprocess
import platform
import webbrowser
from datetime import datetime
from pathlib import Path

# ── Event bus (para push de eventos ao frontend) ──────────────────────────────
_events = []
_event_lock = threading.Lock()
_logs = []
_log_lock = threading.Lock()

def push_event(event_type: str, data):
    with _event_lock:
        _events.append({"type": event_type, "data": data, "ts": time.time()})
        if len(_events) > 100:
            _events.pop(0)

def add_log(source: str, message: str):
    with _log_lock:
        entry = {
            "source": source,
            "category": source,
            "message": message,
            "time": datetime.now().strftime("%H:%M:%S")
        }
        _logs.append(entry)
        if len(_logs) > 300:
            _logs.pop(0)
    print(f"[{entry['time']}] [{source.upper()}] {message}")
    push_event("log", entry)


# Cursor for new-log polling
_log_cursor = 0
_cursor_lock = threading.Lock()


class JarvisAPI:
    """API exposta ao JavaScript via pywebview."""

    def __init__(self):
        self._history = []
        self._muted = False
        self._monitor_thread = None
        self._start_monitor()

    # ── Logs & Events ─────────────────────────────────────────────────────────
    def get_logs(self):
        with _log_lock:
            return list(_logs)

    def get_new_logs(self) -> list:
        """Returns only new log entries since last call (for UI polling)."""
        global _log_cursor
        with _cursor_lock:
            with _log_lock:
                new = _logs[_log_cursor:]
                _log_cursor = len(_logs)
            return new

    def poll_events(self, since_ts: float = 0) -> list:
        with _event_lock:
            return [e for e in _events if e["ts"] > since_ts]

    # ── process_message — main entry for v7.0 UI ────────────────────────────
    def process_message(self, text: str) -> str:
        """Single entry-point used by the new UI. Returns plain string."""
        add_log("usuário", text[:120])
        try:
            from app.agent import classify_intent, dispatch
            intent = classify_intent(text)
            result = dispatch(intent, text)
            if result:
                add_log("jarvis", result[:120])
                self._speak_bg(result)
                return result
        except Exception as e:
            add_log("agent", f"Agent error: {e}")
        # Fallback to pure GPT chat
        try:
            from app.assistant import process_message as gpt_chat
            response = gpt_chat(text)
            add_log("jarvis", response[:120])
            self._speak_bg(response)
            return response
        except Exception as e:
            return f"Erro: {e}"

    # ── Chat — Intent Router v6.0 ──────────────────────────────────────────────
    def send_message(self, text: str) -> dict:
        from app.assistant import process_message
        try:
            add_log("usuário", text[:100])

            # ── Intent Router: frase → JSON estruturado ──────────────────────
            try:
                from app.intent_router import route
                from app.tools.executor import execute
                intent = route(text)
                action = intent["action"]

                # Emite badge de intent para o frontend
                push_event("intent_badge", {
                    "action": action,
                    "risk": intent["risk"],
                    "raw_intent": intent.get("raw_intent", ""),
                })

                # Log na nota diária do Obsidian
                try:
                    from app.obsidian import append_to_daily
                    append_to_daily(f"Comando: {text[:80]} → {action}")
                except Exception:
                    pass

                if action != "chat":
                    result = execute(intent, text)

                    # Precisa de confirmação
                    if result.get("confirm"):
                        push_event("confirm_request", {
                            "token": result["token"],
                            "label": result["description"],
                            "risk": result["risk"],
                        })
                        add_log("security", f"⚠️ Confirmação: {result['description'][:60]}")
                        return {
                            "ok": True,
                            "response": result["response"],
                            "confirm_token": result["token"],
                        }

                    if result["ok"]:
                        response = result["response"]
                        add_log("jarvis", response[:120])
                        push_event("chat_response", {"user": text, "jarvis": response})
                        self._speak_bg(response)
                        return {"ok": True, "response": response, "risk": result.get("risk")}

            except Exception as e:
                add_log("agent", f"Intent router: {e}")

            # ── Fallback: IA pura ────────────────────────────────────────────
            response = process_message(text)
            add_log("jarvis", response[:120])
            push_event("chat_response", {"user": text, "jarvis": response})
            self._speak_bg(response)
            return {"ok": True, "response": response}

        except Exception as e:
            add_log("erro", str(e))
            return {"ok": False, "error": str(e)}

    def _speak_bg(self, text: str):
        if not self._muted and text.strip() not in [".", ""]:
            threading.Thread(target=self._speak_async, args=(text,), daemon=True).start()

    # ── Confirmações de segurança ──────────────────────────────────────────────
    def confirm_action(self, token: str) -> dict:
        from app.security import confirm
        result = confirm(token)
        add_log("security", f"✅ Confirmado: {token}")
        return {"ok": True, "response": result}

    def cancel_action(self, token: str) -> dict:
        from app.security import cancel
        result = cancel(token)
        add_log("security", f"❌ Cancelado: {token}")
        return {"ok": True, "response": result}

    def list_pending_confirmations(self) -> dict:
        from app.security import list_pending
        return {"ok": True, "pending": list_pending()}

    def _handle_command(self, text: str):
        """Trata comandos de automação sem chamar a IA."""
        from app.automation import (
            open_application, close_application, activate_profile,
            git_command, process_clipboard, run_code_snippet,
            open_spotify_search, open_youtube_search, kill_process
        )
        t = text.lower().strip()

        # Perfis
        for p in ["trabalho", "foco", "estudo", "jogo", "relaxar"]:
            if f"modo {p}" in t:
                return activate_profile(p)

        # Git
        if t.startswith("git ") or "commit" in t or "push" in t or "git pull" in t:
            if "commit" in t:
                msg = t.split("commit", 1)[-1].strip().strip('"').strip("'")
                return git_command("commit", msg or "")
            if "push" in t:
                return git_command("push")
            if "pull" in t:
                return git_command("pull")
            if "branch" in t:
                name = t.replace("branch", "").replace("criar", "").strip()
                return git_command("branch", name)
            if "status" in t:
                return git_command("status")
            if "log" in t:
                return git_command("log")

        # Clipboard
        if "clipboard" in t or "área de transferência" in t or "copiado" in t:
            action = t.replace("clipboard", "").replace("área de transferência", "").strip()
            return process_clipboard(action)

        # Matar processo
        if "matar processo" in t or "kill" in t:
            target = t.replace("matar processo", "").replace("kill", "").strip()
            return kill_process(target)

        # Apps
        for kw in ["abrir ", "abre ", "abra "]:
            if t.startswith(kw):
                return open_application(t[len(kw):].strip())

        for kw in ["fechar ", "fecha "]:
            if t.startswith(kw):
                return close_application(t[len(kw):].strip())

        # Spotify
        if "spotify" in t and any(k in t for k in ["toca", "play", "tocar", "música", "musica"]):
            q = t.replace("spotify", "").replace("toca", "").replace("play", "").replace("tocar", "").replace("música", "").replace("musica", "").strip()
            return open_spotify_search(q)

        # YouTube
        if "youtube" in t and any(k in t for k in ["toca", "play", "tocar", "busca", "pesquisa", "abrir"]):
            q = t.replace("youtube", "").replace("toca", "").replace("play", "").replace("tocar", "").replace("busca", "").replace("pesquisa", "").replace("abrir", "").strip()
            return open_youtube_search(q)

        return None  # Vai para IA

    def _speak_async(self, text: str):
        try:
            from app.voice import speak
            speak(text)
        except Exception:
            pass

    # ── System Info ───────────────────────────────────────────────────────────
    def get_system_stats(self) -> dict:
        """Compact stats used by new UI's system panel."""
        try:
            import psutil
            cpu = psutil.cpu_percent(interval=0.3)
            ram = psutil.virtual_memory()
            disk = psutil.disk_usage("/")
            return {"cpu": round(cpu, 1), "ram": round(ram.percent, 1), "disk": round(disk.percent, 1)}
        except Exception as e:
            return {"cpu": 0, "ram": 0, "disk": 0}

    def get_system_info(self) -> dict:
        try:
            import psutil
            cpu = psutil.cpu_percent(interval=0.5)
            ram = psutil.virtual_memory()
            disk = psutil.disk_usage("/")
            return {
                "cpu": round(cpu, 1),
                "ram_used": round(ram.used / 1e9, 1),
                "ram_total": round(ram.total / 1e9, 1),
                "ram_pct": ram.percent,
                "disk_used": round(disk.used / 1e9, 1),
                "disk_total": round(disk.total / 1e9, 1),
                "disk_pct": disk.percent,
                "platform": platform.system(),
                "time": datetime.now().strftime("%H:%M:%S"),
                "date": datetime.now().strftime("%d/%m/%Y"),
            }
        except Exception as e:
            return {"error": str(e)}

    def get_top_processes(self) -> list:
        try:
            import psutil
            procs = []
            for p in psutil.process_iter(["name", "pid", "cpu_percent", "memory_percent"]):
                try:
                    procs.append({
                        "name": p.info["name"],
                        "pid": p.info["pid"],
                        "cpu": round(p.info["cpu_percent"] or 0, 1),
                        "ram": round(p.info["memory_percent"] or 0, 1),
                    })
                except:
                    pass
            return sorted(procs, key=lambda x: x["cpu"], reverse=True)[:10]
        except:
            return []

    # ── App Control ───────────────────────────────────────────────────────────
    def open_app(self, app_name: str) -> dict:
        from app.automation import open_application
        result = open_application(app_name)
        add_log("automação", result)
        return {"ok": True, "message": result}

    def close_app(self, app_name: str) -> dict:
        from app.automation import close_application
        result = close_application(app_name)
        add_log("automação", result)
        return {"ok": True, "message": result}

    def activate_profile(self, name: str) -> dict:
        from app.automation import activate_profile
        result = activate_profile(name)
        add_log("perfil", result)
        return {"ok": True, "message": result}

    def get_installed_apps(self) -> list:
        from app.automation import scan_installed_apps
        return scan_installed_apps()

    # ── VS Code / Terminal ────────────────────────────────────────────────────
    def open_vscode(self, path: str = "") -> dict:
        from app.automation import open_vscode_with_path
        result = open_vscode_with_path(path)
        add_log("código", result)
        return {"ok": True, "message": result}

    def open_terminal(self, command: str = "") -> dict:
        from app.automation import open_terminal_with_command
        result = open_terminal_with_command(command)
        add_log("terminal", result)
        return {"ok": True, "message": result}

    def run_code(self, code: str, language: str = "python") -> dict:
        from app.automation import run_code_snippet
        result = run_code_snippet(code, language)
        add_log("código", f"Executando {language}... {'OK' if result['ok'] else 'ERRO'}")
        return result

    def write_and_open_code(self, filename: str, code: str) -> dict:
        from app.automation import write_file_and_open_vscode
        result = write_file_and_open_vscode(filename, code)
        add_log("código", result)
        return {"ok": True, "message": result}

    # ── Screenshot + Vision ───────────────────────────────────────────────────
    def take_screenshot(self, question: str = "") -> dict:
        from app.automation import take_screenshot
        from app.assistant import analyze_screenshot
        path = take_screenshot()
        if not path:
            return {"ok": False, "error": "Falha na screenshot"}
        add_log("visão", f"Screenshot: {path}")
        analysis = ""
        if question or True:  # sempre analisa
            analysis = analyze_screenshot(path, question)
            add_log("visão", analysis[:100])
        return {"ok": True, "path": path, "analysis": analysis}

    def get_screenshot_b64(self, question: str = "") -> dict:
        """Captura screenshot e retorna como base64 + análise GPT-4o Vision."""
        import base64
        from app.automation import take_screenshot
        from app.assistant import analyze_screenshot
        path = take_screenshot()
        if not path:
            return {"ok": False, "error": "Falha na captura de tela"}
        try:
            with open(path, "rb") as f:
                img_b64 = base64.b64encode(f.read()).decode()
        except Exception as e:
            return {"ok": False, "error": str(e)}
        add_log("visão", "📸 Tela capturada — analisando...")
        analysis = analyze_screenshot(path, question)
        add_log("visão", analysis[:120])
        push_event("screen_analysis", {"analysis": analysis})
        return {"ok": True, "image_b64": img_b64, "analysis": analysis}

    def watch_screen_once(self, question: str = "") -> dict:
        """Captura + analisa sem retornar a imagem (leve, para análise silenciosa)."""
        from app.automation import take_screenshot
        from app.assistant import analyze_screenshot
        path = take_screenshot()
        if not path:
            return {"ok": False, "error": "Falha na captura"}
        analysis = analyze_screenshot(path, question or "O que está acontecendo na tela do usuário? Seja conciso.")
        add_log("visão", f"👁️ {analysis[:100]}")
        push_event("screen_watch", {"analysis": analysis})
        return {"ok": True, "analysis": analysis}

    # ── Git ───────────────────────────────────────────────────────────────────
    def git_action(self, action: str, args: str = "", repo_path: str = "") -> dict:
        from app.automation import git_command
        result = git_command(action, args, repo_path)
        add_log("git", result)
        return {"ok": True, "message": result}

    # ── Clipboard ─────────────────────────────────────────────────────────────
    def get_clipboard(self) -> dict:
        from app.automation import get_clipboard
        content = get_clipboard()
        return {"ok": True, "content": content}

    def process_clipboard(self, action: str = "") -> dict:
        from app.automation import process_clipboard
        result = process_clipboard(action)
        return {"ok": True, "message": result}

    def set_clipboard(self, text: str) -> dict:
        from app.automation import set_clipboard
        ok = set_clipboard(text)
        return {"ok": ok}

    # ── Memory / Notes ────────────────────────────────────────────────────────
    def save_note(self, content: str, title: str = "", tags: str = "") -> dict:
        from app.memory import save_note
        nid = save_note(content, title, tags)
        add_log("notas", f"Nota #{nid} salva.")
        return {"ok": True, "id": nid}

    def list_notes(self, search: str = "") -> dict:
        from app.memory import list_notes
        notes = list_notes(search)
        return {"ok": True, "notes": notes}

    def delete_note(self, note_id: int) -> dict:
        from app.memory import delete_note
        delete_note(note_id)
        return {"ok": True}

    def export_notes(self, fmt: str = "md") -> dict:
        from app.memory import export_notes
        content = export_notes(fmt)
        ext = "md" if fmt == "md" else "txt"
        path = str(Path.home() / f"jarvis_notes_{datetime.now().strftime('%Y%m%d_%H%M')}.{ext}")
        Path(path).write_text(content, encoding="utf-8")
        add_log("notas", f"Exportado: {path}")
        return {"ok": True, "path": path, "content": content}

    def set_preference(self, key: str, value) -> dict:
        from app.memory import set_preference
        set_preference(key, value)
        return {"ok": True}

    def get_all_preferences(self) -> dict:
        from app.memory import get_all_preferences
        return get_all_preferences()

    # ── Search ────────────────────────────────────────────────────────────────
    def web_search(self, query: str) -> dict:
        from app.assistant import search_web_summary
        result = search_web_summary(query)
        add_log("pesquisa", f"Pesquisa: {query}")
        return {"ok": True, "result": result}

    def open_url(self, url: str) -> dict:
        webbrowser.open(url)
        return {"ok": True}

    # ── Media ─────────────────────────────────────────────────────────────────
    def open_spotify(self, query: str) -> dict:
        from app.automation import open_spotify_search
        result = open_spotify_search(query)
        return {"ok": True, "message": result}

    def open_youtube(self, query: str) -> dict:
        from app.automation import open_youtube_search
        result = open_youtube_search(query)
        return {"ok": True, "message": result}

    # ── System Monitor ────────────────────────────────────────────────────────
    def kill_process(self, pid_or_name: str) -> dict:
        from app.automation import kill_process
        result = kill_process(pid_or_name)
        add_log("sistema", result)
        return {"ok": True, "message": result}

    def _start_monitor(self):
        """Monitor de CPU/RAM em background."""
        def monitor():
            import psutil
            while True:
                time.sleep(30)
                try:
                    from app.automation import check_high_usage
                    status = check_high_usage()
                    if status["alerts"]:
                        for alert in status["alerts"]:
                            msg = (
                                f"⚠️ CPU alta: {alert['value']:.0f}% — "
                                f"Top: {alert['top_procs'][0] if alert['top_procs'] else '?'}"
                                if alert["type"] == "cpu" else
                                f"⚠️ RAM alta: {alert['value']:.0f}% — "
                                f"Top: {alert['top_procs'][0] if alert['top_procs'] else '?'}"
                            )
                            add_log("monitor", msg)
                            push_event("alert", {"type": alert["type"], "value": alert["value"],
                                                  "top_procs": alert["top_procs"]})
                except:
                    pass
        threading.Thread(target=monitor, daemon=True).start()

    # ── Mute ─────────────────────────────────────────────────────────────────
    def toggle_mute(self) -> dict:
        self._muted = not self._muted
        status = "MUDO" if self._muted else "ATIVO"
        add_log("sistema", f"Voz: {status}")
        return {"muted": self._muted}

    def get_status(self) -> dict:
        return {"muted": self._muted}

    # ── Self-repair ───────────────────────────────────────────────────────────
    def self_repair(self) -> dict:
        add_log("sistema", "🔧 Auto-reparo iniciado...")
        threading.Thread(target=self._do_repair, daemon=True).start()
        return {"ok": True}

    def _do_repair(self):
        import subprocess, sys
        result = subprocess.run(
            [sys.executable, "-m", "pip", "install", "-q", "-r",
             str(Path(__file__).parent.parent / "requirements.txt")],
            capture_output=True, text=True
        )
        add_log("sistema", f"Auto-reparo: {'OK' if result.returncode == 0 else result.stderr[:80]}")

    # ── Scheduler / Agenda ────────────────────────────────────────────────────
    def get_scheduler_status(self) -> dict:
        from app.scheduler import get_status
        return get_status()

    def add_reminder(self, message: str, in_seconds: int = 60) -> dict:
        from app.scheduler import add_reminder
        result = add_reminder(message, in_seconds)
        add_log("agenda", result)
        return {"ok": True, "message": result}

    def list_reminders(self) -> dict:
        from app.scheduler import list_reminders
        return {"ok": True, "reminders": list_reminders()}

    # ── Modo Gamer ────────────────────────────────────────────────────────────
    def get_gamer_status(self) -> dict:
        from app.gamer import get_status
        return get_status()

    def toggle_gamer_mode(self) -> dict:
        from app.gamer import toggle_gamer_mode
        msg = toggle_gamer_mode()
        return {"ok": True, "message": msg}

    # ── WhatsApp ──────────────────────────────────────────────────────────────
    def send_whatsapp(self, phone: str, message: str) -> dict:
        from app.messaging import send_whatsapp_message
        result = send_whatsapp_message(phone, message)
        return {"ok": True, "message": result}

    # ── Config ────────────────────────────────────────────────────────────────
    def get_config(self, section: str = None) -> dict:
        from app.config_loader import load_config, get as cfg_get
        if section:
            return {"ok": True, "data": cfg_get(section)}
        return {"ok": True, "data": load_config()}

    def reload_config(self) -> dict:
        from app.config_loader import reload
        reload()
        add_log("sistema", "⚙️ Config recarregada.")
        return {"ok": True}

    # ── Intent classify (exposto para debug) ──────────────────────────────────
    def classify_intent(self, text: str) -> dict:
        try:
            from app.agent import classify_intent
            return {"ok": True, "result": classify_intent(text)}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    # ── Obsidian ──────────────────────────────────────────────────────────────
    def obsidian_create(self, title: str, content: str,
                        folder: str = "Inbox", tags: str = "") -> dict:
        from app.obsidian import create_note
        result = create_note(title, content, folder,
                             [t.strip() for t in tags.split(",") if t.strip()])
        add_log("obsidian", result)
        return {"ok": True, "message": result}

    def obsidian_search(self, query: str) -> dict:
        from app.obsidian import search_notes
        results = search_notes(query)
        return {"ok": True, "results": results}

    def obsidian_list_recent(self) -> dict:
        from app.obsidian import list_recent
        return {"ok": True, "notes": list_recent(15)}

    def obsidian_get_vault_path(self) -> dict:
        from app.obsidian import get_vault_path
        return {"ok": True, "path": get_vault_path()}

    def obsidian_open(self) -> dict:
        """Abre o Obsidian (se instalado)."""
        from app.automation import open_application
        result = open_application("obsidian")
        return {"ok": True, "message": result}

    # ── Voz ───────────────────────────────────────────────────────────────────
    def get_voice_status(self) -> dict:
        """Returns voice listener status for UI polling."""
        try:
            from app.listener import get_status as listener_status
            return {"ok": True, **listener_status()}
        except Exception:
            pass
        try:
            from app.tools.voice_engine import get_voice_status
            return {"ok": True, **get_voice_status()}
        except Exception:
            return {"ok": True, "listening": False, "last_text": "", "last_response": ""}

    def speak_text(self, text: str) -> dict:
        try:
            from app.voice import speak_async
            speak_async(text)
        except Exception:
            pass
        return {"ok": True}

    # ── Web real ──────────────────────────────────────────────────────────────
    def web_search(self, query: str) -> dict:
        try:
            from app.tools.web import search_web
            result = search_web(query)
        except Exception:
            import webbrowser
            webbrowser.open(f"https://google.com/search?q={query}")
            result = {"ok": True, "message": f"Pesquisando: {query}"}
        add_log("web", f"Pesquisa: {query}")
        return result

    def web_summarize(self, url: str) -> dict:
        from app.tools.web import summarize_url
        return summarize_url(url)

    def github_search(self, query: str) -> dict:
        from app.tools.web import github_search
        result = github_search(query)
        return {"ok": True, "message": result}

    # ── Git melhorado ─────────────────────────────────────────────────────────
    def git_status(self, repo: str = "") -> dict:
        from app.tools.git_tools import status
        return status(repo)

    def git_diff(self, repo: str = "") -> dict:
        from app.tools.git_tools import diff
        return diff(repo)

    def git_suggest_message(self, repo: str = "") -> dict:
        from app.tools.git_tools import suggest_commit_message
        msg = suggest_commit_message(repo)
        return {"ok": True, "message": msg}

    def git_commit_safe(self, message: str, repo: str = "") -> dict:
        """Commit com preview — passa pelo sistema de permissões."""
        from app.tools.git_tools import commit
        from app.permissions import check_permission
        result = check_permission(
            "git.commit", {"message": message, "repo": repo},
            lambda: commit(message, repo)["output"]
        )
        if result.get("confirm"):
            push_event("confirm_request", {
                "token": result["token"],
                "label": result["description"],
                "risk": result["risk"],
            })
            return {"ok": False, "confirm": True, "token": result["token"],
                    "description": result["description"]}
        return {"ok": result["ok"],
                "message": result.get("result") or result.get("error", "")}

    def git_push_safe(self, repo: str = "") -> dict:
        from app.tools.git_tools import push
        from app.permissions import check_permission
        result = check_permission(
            "git.push", {"repo": repo},
            lambda: push(repo)["output"]
        )
        if result.get("confirm"):
            push_event("confirm_request", {
                "token": result["token"],
                "label": result["description"],
                "risk": result["risk"],
            })
            return {"ok": False, "confirm": True, "token": result["token"],
                    "description": result["description"]}
        return {"ok": result["ok"],
                "message": result.get("result") or result.get("error", "")}

    # ── Permissões ────────────────────────────────────────────────────────────
    def get_permissions_map(self) -> dict:
        from app.permissions import ACTION_RISK
        return {"ok": True, "actions": {k: v.value for k, v in ACTION_RISK.items()}}

    # ── Intent debug ──────────────────────────────────────────────────────────
    def debug_intent(self, text: str) -> dict:
        from app.intent_router import route
        result = route(text)
        return {"ok": True, "intent": result}

