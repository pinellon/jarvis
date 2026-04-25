"""
app/tools/executor.py — Executor central de ferramentas
J.A.R.V.I.S. v6.0

Recebe intent_router output → valida permissão → executa ferramenta certa.
A IA não executa comando direto. Sempre passa por aqui.
"""

from app.logger import get_logger
from app.permissions import check_permission

log = get_logger("executor")


def execute(intent: dict, original_text: str) -> dict:
    """
    Ponto único de execução.
    intent = output do intent_router.route()
    Retorna {"ok": bool, "response": str, "confirm": bool?, "token": str?}
    """
    action  = intent["action"]
    params  = intent.get("params", {})

    # Define o callback da ferramenta
    cb = _get_callback(action, params, original_text)
    if cb is None:
        return {"ok": False, "response": f"Ferramenta não implementada: {action}"}

    # Passa pelo sistema de permissões
    perm = check_permission(action, params, cb)

    if perm.get("confirm"):
        return {
            "ok": False,
            "confirm": True,
            "token": perm["token"],
            "description": perm["description"],
            "risk": perm["risk"],
            "response": f"⚠️ Ação de risco {perm['risk'].upper()} — confirme: {perm['description']}",
        }

    if not perm["ok"]:
        return {"ok": False, "response": f"Erro: {perm.get('error', 'desconhecido')}"}

    result = perm.get("result", "")
    return {"ok": True, "response": str(result) if result is not None else "Feito.", "risk": perm["risk"]}


# ── Dispatch de callbacks ─────────────────────────────────────────────────────

def _get_callback(action: str, params: dict, original_text: str):
    """Retorna função lambda para a ferramenta correta."""

    # ── TEMPO ─────────────────────────────────────────────────
    if action == "time":
        from datetime import datetime
        return lambda: f"São {datetime.now().strftime('%H:%M:%S')}, senhor."

    # ── STATUS DO SISTEMA ──────────────────────────────────────
    if action == "system.status":
        return _tool_system_status

    # ── NOTES ─────────────────────────────────────────────────
    if action == "note.save":
        return lambda: _tool_note_save(params)
    if action == "note.list":
        return lambda: _tool_note_list(params)
    if action == "note.export":
        return lambda: _tool_note_export(params)

    # ── OBSIDIAN ───────────────────────────────────────────────
    if action == "obsidian.create":
        return lambda: _tool_obsidian_create(params)
    if action == "obsidian.read":
        return lambda: _tool_obsidian_read(params)

    # ── LEMBRETES ──────────────────────────────────────────────
    if action == "reminder.add":
        return lambda: _tool_reminder_add(params)
    if action == "reminder.list":
        return lambda: _tool_reminder_list()

    # ── APPS ───────────────────────────────────────────────────
    if action == "app.open":
        return lambda: _tool_app_open(params)
    if action == "app.close":
        return lambda: _tool_app_close(params)
    if action == "browser.open":
        return lambda: _tool_browser_open(params)

    # ── PERFIL ─────────────────────────────────────────────────
    if action == "profile.activate":
        return lambda: _tool_profile(params)

    # ── MÍDIA ─────────────────────────────────────────────────
    if action == "spotify.play":
        return lambda: _tool_spotify_play(params)
    if action == "spotify.pause":
        return lambda: _tool_spotify_pause()
    if action == "youtube.search":
        return lambda: _tool_youtube(params)

    # ── WEB ────────────────────────────────────────────────────
    if action == "web.search":
        return lambda: _tool_web_search(params)

    # ── CLIPBOARD ─────────────────────────────────────────────
    if action == "clipboard.read":
        return lambda: _tool_clipboard_read()
    if action == "clipboard.process":
        return lambda: _tool_clipboard_process(params)

    # ── TELA ───────────────────────────────────────────────────
    if action == "screen.capture":
        return lambda: _tool_screen_capture(params)
    if action == "screen.watch":
        return lambda: "Watch mode — ative pelo painel visual."

    # ── PROCESSOS ─────────────────────────────────────────────
    if action == "process.kill":
        return lambda: _tool_kill_process(params)

    # ── GIT ────────────────────────────────────────────────────
    if action in ("git.status", "git.diff", "git.commit",
                  "git.push", "git.pull", "git.branch", "git.log"):
        git_action = action.split(".")[1]
        return lambda: _tool_git(git_action, params)

    # ── VS CODE ────────────────────────────────────────────────
    if action == "vscode.open":
        return lambda: _tool_vscode_open(params)
    if action == "vscode.create_file":
        return lambda: _tool_vscode_create(params)

    # ── CÓDIGO ─────────────────────────────────────────────────
    if action == "code.run":
        return lambda: _tool_code_run(params)

    # ── GAMER ──────────────────────────────────────────────────
    if action == "gamer.toggle":
        return lambda: _tool_gamer_toggle()

    return None


# ── Implementações das ferramentas ────────────────────────────────────────────

def _tool_system_status():
    import psutil
    cpu = psutil.cpu_percent(interval=0.5)
    ram = psutil.virtual_memory()
    disk = psutil.disk_usage("/")
    return (f"CPU: {cpu:.0f}% | RAM: {ram.percent:.0f}% "
            f"({ram.used/1e9:.1f}/{ram.total/1e9:.1f} GB) | "
            f"Disco: {disk.percent:.0f}%")

def _tool_note_save(params):
    from app.memory import save_note
    nid = save_note(params.get("content",""), params.get("title",""), params.get("tags",""))
    return f"Nota #{nid} salva."

def _tool_note_list(params):
    from app.memory import list_notes
    notes = list_notes(params.get("search",""))
    if not notes: return "Nenhuma nota."
    return "\n".join([f"#{n['id']}: {n['title'] or n['content'][:40]}" for n in notes[:5]])

def _tool_note_export(params):
    from app.memory import export_notes
    from pathlib import Path
    from datetime import datetime
    fmt = params.get("format", "md")
    content = export_notes(fmt)
    path = Path.home() / f"jarvis_notes_{datetime.now().strftime('%Y%m%d_%H%M')}.{fmt}"
    path.write_text(content, encoding="utf-8")
    return f"Exportado: {path}"

def _tool_obsidian_create(params):
    from app.obsidian import create_note
    return create_note(
        title=params.get("title", "Nota Jarvis"),
        content=params.get("content", ""),
        folder=params.get("folder", "Inbox"),
        tags=params.get("tags", []),
    )

def _tool_obsidian_read(params):
    from app.obsidian import read_note
    return read_note(params.get("title_or_path", ""))

def _tool_reminder_add(params):
    from app.scheduler import add_reminder
    mins = params.get("minutes", 5)
    return add_reminder(params.get("message", "Lembrete"), int(mins) * 60)

def _tool_reminder_list():
    from app.scheduler import list_reminders
    rs = list_reminders()
    if not rs: return "Nenhum lembrete ativo."
    from datetime import datetime
    return "\n".join([f"⏰ {r['message']} às {datetime.fromtimestamp(r['ts']).strftime('%H:%M')}" for r in rs])

def _tool_app_open(params):
    from app.automation import open_application
    return open_application(params.get("app", ""))

def _tool_app_close(params):
    from app.automation import close_application
    return close_application(params.get("app", ""))

def _tool_browser_open(params):
    import webbrowser
    url = params.get("url", "https://google.com")
    if not url.startswith("http"):
        url = "https://" + url
    webbrowser.open(url)
    return f"Abrindo: {url}"

def _tool_profile(params):
    from app.automation import activate_profile
    return activate_profile(params.get("profile", "trabalho"))

def _tool_spotify_play(params):
    from app.automation import open_spotify_search
    q = params.get("query", "")
    return open_spotify_search(q) if q else "O que deseja tocar?"

def _tool_spotify_pause():
    import subprocess, platform
    if platform.system() == "Windows":
        subprocess.run(["powershell", "-c",
                        "(New-Object -ComObject WScript.Shell).SendKeys(' ')"], check=False)
    return "Spotify pausado."

def _tool_youtube(params):
    from app.automation import open_youtube_search
    return open_youtube_search(params.get("query", ""))

def _tool_web_search(params):
    from app.assistant import search_web_summary
    q = params.get("query", "")
    result = search_web_summary(q)
    return result.get("resumo", "Sem resultado.") + f"\n🔗 {result.get('fonte_url','')}"

def _tool_clipboard_read():
    from app.automation import get_clipboard
    content = get_clipboard()
    return content[:500] if content else "Clipboard vazio."

def _tool_clipboard_process(params):
    from app.automation import process_clipboard
    return process_clipboard(params.get("instruction", ""))

def _tool_screen_capture(params):
    from app.automation import take_screenshot
    from app.assistant import analyze_screenshot
    path = take_screenshot()
    if not path: return "Falha na screenshot."
    return analyze_screenshot(path, params.get("question", ""))

def _tool_kill_process(params):
    from app.automation import kill_process
    return kill_process(params.get("target", ""))

def _tool_git(action, params):
    from app.automation import git_command
    # Para commit/push: preview primeiro
    if action == "commit":
        msg = params.get("message", "")
        # Garante que há conteúdo para commitar
        status = git_command("status", "")
        if "nothing to commit" in status.lower():
            return "Nada para commitar."
        return git_command("commit", msg)
    return git_command(action, params.get("args", ""))

def _tool_vscode_open(params):
    from app.automation import open_vscode_with_path
    return open_vscode_with_path(params.get("path", ""))

def _tool_vscode_create(params):
    from app.automation import write_file_and_open_vscode
    return write_file_and_open_vscode(
        params.get("filename", "novo_arquivo.py"),
        params.get("content", "")
    )

def _tool_code_run(params):
    from app.automation import run_code_snippet
    r = run_code_snippet(params.get("code", ""), params.get("language", "python"))
    if r["ok"]:
        return r["stdout"].strip() or "Executado sem output."
    return f"Erro:\n{r['stderr'][:300]}"

def _tool_gamer_toggle():
    from app.gamer import toggle_gamer_mode
    return toggle_gamer_mode()
