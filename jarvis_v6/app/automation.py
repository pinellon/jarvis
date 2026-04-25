"""
app/automation.py — Automação total: apps, Git, clipboard, perfis, mídia
J.A.R.V.I.S. v4.0
"""

import os
import sys
import platform
import subprocess
import tempfile
import webbrowser
import threading
import time
from pathlib import Path
from datetime import datetime

SYSTEM = platform.system()

# ── App Map ───────────────────────────────────────────────────────────────────
APP_MAP = {
    # Browsers
    "chrome": {"Windows": "chrome", "Darwin": "Google Chrome", "Linux": "google-chrome"},
    "firefox": {"Windows": "firefox", "Darwin": "Firefox", "Linux": "firefox"},
    "edge": {"Windows": "msedge", "Darwin": "Microsoft Edge", "Linux": "microsoft-edge"},
    "brave": {"Windows": "brave", "Darwin": "Brave Browser", "Linux": "brave-browser"},
    "opera": {"Windows": "opera", "Darwin": "Opera", "Linux": "opera"},
    # Dev
    "vscode": {"Windows": "code", "Darwin": "code", "Linux": "code"},
    "vs code": {"Windows": "code", "Darwin": "code", "Linux": "code"},
    "code": {"Windows": "code", "Darwin": "code", "Linux": "code"},
    "terminal": {"Windows": "cmd", "Darwin": "Terminal", "Linux": "x-terminal-emulator"},
    "powershell": {"Windows": "powershell", "Darwin": "powershell", "Linux": "powershell"},
    "git bash": {"Windows": "git-bash", "Darwin": "Terminal", "Linux": "bash"},
    "pycharm": {"Windows": "pycharm64", "Darwin": "PyCharm", "Linux": "pycharm"},
    "cursor": {"Windows": "cursor", "Darwin": "Cursor", "Linux": "cursor"},
    # System Tools
    "calculadora": {"Windows": "calc", "Darwin": "Calculator", "Linux": "gnome-calculator"},
    "calculator": {"Windows": "calc", "Darwin": "Calculator", "Linux": "gnome-calculator"},
    "notepad": {"Windows": "notepad", "Darwin": "TextEdit", "Linux": "gedit"},
    "bloco de notas": {"Windows": "notepad", "Darwin": "TextEdit", "Linux": "gedit"},
    "explorador": {"Windows": "explorer", "Darwin": "Finder", "Linux": "nautilus"},
    "gerenciador de tarefas": {"Windows": "taskmgr", "Darwin": "Activity Monitor", "Linux": "gnome-system-monitor"},
    "task manager": {"Windows": "taskmgr", "Darwin": "Activity Monitor", "Linux": "gnome-system-monitor"},
    "paint": {"Windows": "mspaint", "Darwin": "Preview", "Linux": "gimp"},
    "word": {"Windows": "winword", "Darwin": "Microsoft Word", "Linux": "libreoffice --writer"},
    "excel": {"Windows": "excel", "Darwin": "Microsoft Excel", "Linux": "libreoffice --calc"},
    "discord": {"Windows": "discord", "Darwin": "Discord", "Linux": "discord"},
    "telegram": {"Windows": "telegram", "Darwin": "Telegram", "Linux": "telegram-desktop"},
    "whatsapp desktop": {"Windows": "whatsapp", "Darwin": "WhatsApp", "Linux": "whatsapp-desktop"},
    # Media
    "spotify": {"Windows": "spotify", "Darwin": "Spotify", "Linux": "spotify"},
    "vlc": {"Windows": "vlc", "Darwin": "VLC", "Linux": "vlc"},
    "obs": {"Windows": "obs64", "Darwin": "OBS", "Linux": "obs"},
    # Games / Launchers
    "steam": {"Windows": "steam", "Darwin": "Steam", "Linux": "steam"},
    "epic": {"Windows": "EpicGamesLauncher", "Darwin": "Epic Games Launcher", "Linux": "epic-games-launcher"},
    "league of legends": {"Windows": "LeagueClient", "Darwin": "LeagueClient", "Linux": "leagueclient"},
    "valorant": {"Windows": "VALORANT-Win64-Shipping", "Darwin": "", "Linux": ""},
    "minecraft": {"Windows": "javaw", "Darwin": "Minecraft", "Linux": "minecraft"},
}

WEB_URLS = {
    "youtube": "https://youtube.com",
    "github": "https://github.com",
    "google": "https://google.com",
    "gmail": "https://mail.google.com",
    "whatsapp": "https://web.whatsapp.com",
    "netflix": "https://netflix.com",
    "prime": "https://primevideo.com",
    "prime video": "https://primevideo.com",
    "disney": "https://disneyplus.com",
    "disney+": "https://disneyplus.com",
    "crunchyroll": "https://crunchyroll.com",
    "globoplay": "https://globoplay.globo.com",
    "twitch": "https://twitch.tv",
    "chatgpt": "https://chat.openai.com",
    "reddit": "https://reddit.com",
    "twitter": "https://twitter.com",
    "x": "https://x.com",
    "instagram": "https://instagram.com",
    "linkedin": "https://linkedin.com",
    "notion": "https://notion.so",
}

# ── App Scanning (lê apps instalados dinamicamente) ───────────────────────────
_installed_apps_cache: list = []
_apps_cache_time: float = 0

def scan_installed_apps() -> list:
    """Escaneia apps instalados no sistema."""
    global _installed_apps_cache, _apps_cache_time
    if time.time() - _apps_cache_time < 300 and _installed_apps_cache:
        return _installed_apps_cache

    apps = []
    try:
        if SYSTEM == "Windows":
            import winreg
            for hive in [winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER]:
                for path in [
                    r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
                    r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"
                ]:
                    try:
                        key = winreg.OpenKey(hive, path)
                        for i in range(winreg.QueryInfoKey(key)[0]):
                            try:
                                sub = winreg.OpenKey(key, winreg.EnumKey(key, i))
                                name, _ = winreg.QueryValueEx(sub, "DisplayName")
                                loc, _ = winreg.QueryValueEx(sub, "InstallLocation")
                                if name and loc:
                                    apps.append({"name": name, "path": loc})
                            except:
                                pass
                    except:
                        pass
        elif SYSTEM == "Darwin":
            result = subprocess.run(
                ["find", "/Applications", "-maxdepth", "2", "-name", "*.app"],
                capture_output=True, text=True, timeout=5
            )
            for line in result.stdout.splitlines():
                name = Path(line).stem
                apps.append({"name": name, "path": line})
        else:
            result = subprocess.run(
                ["find", "/usr/share/applications", "-name", "*.desktop"],
                capture_output=True, text=True, timeout=5
            )
            for f in result.stdout.splitlines():
                try:
                    content = Path(f).read_text(errors="ignore")
                    for line in content.splitlines():
                        if line.startswith("Name=") and "=" in line:
                            apps.append({"name": line.split("=", 1)[1], "path": f})
                            break
                except:
                    pass
    except Exception as e:
        pass

    _installed_apps_cache = apps
    _apps_cache_time = time.time()
    return apps

def find_app_path(app_name: str) -> str:
    """Busca app pelo nome nos apps instalados."""
    name_lower = app_name.lower()
    for app in scan_installed_apps():
        if name_lower in app["name"].lower():
            return app.get("path", "")
    return ""

# ── Open Application ──────────────────────────────────────────────────────────
def open_application(app_name: str) -> str:
    name = app_name.lower().strip()

    # Web URLs diretos
    if name in WEB_URLS:
        webbrowser.open(WEB_URLS[name])
        return f"{app_name} aberto."

    # APP_MAP estático
    cmd = None
    if name in APP_MAP and APP_MAP[name]:
        cmd = APP_MAP[name].get(SYSTEM, name)

    try:
        if cmd:
            if SYSTEM == "Windows":
                subprocess.Popen(cmd, shell=True, creationflags=subprocess.CREATE_NEW_CONSOLE)
            elif SYSTEM == "Darwin":
                subprocess.Popen(["open", "-a", cmd])
            else:
                subprocess.Popen([cmd], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return f"{app_name} aberto."

        # Tenta direto pelo nome
        if SYSTEM == "Windows":
            subprocess.Popen(app_name, shell=True)
        elif SYSTEM == "Darwin":
            subprocess.Popen(["open", "-a", app_name])
        else:
            subprocess.Popen([app_name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return f"{app_name} aberto."
    except Exception as e:
        # Tenta scan dinâmico
        path = find_app_path(app_name)
        if path:
            try:
                if SYSTEM == "Windows":
                    os.startfile(path)
                elif SYSTEM == "Darwin":
                    subprocess.Popen(["open", path])
                else:
                    subprocess.Popen([path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return f"{app_name} aberto."
            except:
                pass
        return f"Não consegui abrir {app_name}."

def close_application(app_name: str) -> str:
    name = app_name.lower().strip()
    try:
        import psutil
        killed = []
        for proc in psutil.process_iter(["name", "pid"]):
            if name in proc.info["name"].lower():
                proc.kill()
                killed.append(proc.info["name"])
        if killed:
            return f"Encerrado: {', '.join(set(killed))}"
        return f"Nenhum processo '{app_name}' encontrado."
    except Exception as e:
        return f"Erro ao fechar {app_name}: {e}"

# ── Media ─────────────────────────────────────────────────────────────────────
def open_spotify_search(query: str) -> str:
    url = f"spotify:search:{query.replace(' ', '%20')}"
    try:
        webbrowser.open(url)
        return f"Spotify: {query}"
    except:
        webbrowser.open(f"https://open.spotify.com/search/{query.replace(' ', '%20')}")
        return f"Spotify (web): {query}"

def open_youtube_search(query: str) -> str:
    url = f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}"
    webbrowser.open(url)
    return f"YouTube: {query}"

def open_media(query: str, platform: str = "") -> str:
    """Abre mídia no Spotify ou YouTube."""
    p = platform.lower()
    if p == "spotify":
        return open_spotify_search(query)
    elif p == "youtube":
        return open_youtube_search(query)
    else:
        # Pergunta preferência (retorna prompt para UI)
        return f"__ASK_PLATFORM__{query}"

# ── Git ───────────────────────────────────────────────────────────────────────
def git_command(action: str, args: str = "", repo_path: str = "") -> str:
    cwd = repo_path or os.getcwd()
    try:
        if action == "commit":
            msg = args or f"Commit via JARVIS {datetime.now().strftime('%d/%m %H:%M')}"
            result = subprocess.run(
                ["git", "add", "-A"], cwd=cwd, capture_output=True, text=True
            )
            result2 = subprocess.run(
                ["git", "commit", "-m", msg], cwd=cwd, capture_output=True, text=True
            )
            if result2.returncode == 0:
                return f"Commit: \"{msg}\""
            return f"Erro no commit: {result2.stderr.strip()}"
        elif action == "push":
            result = subprocess.run(
                ["git", "push"], cwd=cwd, capture_output=True, text=True, timeout=30
            )
            return "Push concluído." if result.returncode == 0 else f"Erro push: {result.stderr.strip()}"
        elif action == "pull":
            result = subprocess.run(
                ["git", "pull"], cwd=cwd, capture_output=True, text=True, timeout=30
            )
            return result.stdout.strip() or "Pull concluído."
        elif action == "branch":
            result = subprocess.run(
                ["git", "checkout", "-b", args] if args else ["git", "branch"],
                cwd=cwd, capture_output=True, text=True
            )
            return result.stdout.strip() or f"Branch '{args}' criada."
        elif action == "status":
            result = subprocess.run(
                ["git", "status", "--short"], cwd=cwd, capture_output=True, text=True
            )
            return result.stdout.strip() or "Working tree clean."
        elif action == "log":
            result = subprocess.run(
                ["git", "log", "--oneline", "-5"], cwd=cwd, capture_output=True, text=True
            )
            return result.stdout.strip()
        else:
            result = subprocess.run(
                ["git"] + action.split() + args.split(),
                cwd=cwd, capture_output=True, text=True, timeout=30
            )
            return result.stdout.strip() or result.stderr.strip()
    except subprocess.TimeoutExpired:
        return "Timeout no comando git."
    except FileNotFoundError:
        return "Git não encontrado. Instale em https://git-scm.com"
    except Exception as e:
        return f"Erro git: {e}"

# ── Clipboard ─────────────────────────────────────────────────────────────────
def get_clipboard() -> str:
    try:
        import pyperclip
        return pyperclip.paste()
    except:
        try:
            if SYSTEM == "Windows":
                result = subprocess.run(["powershell", "Get-Clipboard"], capture_output=True, text=True)
                return result.stdout.strip()
            elif SYSTEM == "Darwin":
                result = subprocess.run(["pbpaste"], capture_output=True, text=True)
                return result.stdout.strip()
        except:
            return ""
    return ""

def set_clipboard(text: str) -> bool:
    try:
        import pyperclip
        pyperclip.copy(text)
        return True
    except:
        return False

def process_clipboard(action: str = "") -> str:
    content = get_clipboard()
    if not content:
        return "Clipboard vazio."
    if len(content) > 3000:
        content = content[:3000] + "..."
    from app.assistant import process_message
    prompt = f"{action or 'Analise e resuma este conteúdo'}:\n\n{content}"
    return process_message(prompt)

# ── Environment Profiles ──────────────────────────────────────────────────────
PROFILES = {
    "trabalho": {
        "open": ["chrome", "vscode", "terminal"],
        "close": ["spotify", "steam", "discord"],
        "message": "Modo trabalho ativo.",
    },
    "foco": {
        "open": ["vscode"],
        "close": ["chrome", "spotify", "discord", "steam", "telegram"],
        "message": "Modo foco ativo.",
    },
    "estudo": {
        "open": ["chrome", "notion"],
        "close": ["steam", "discord"],
        "message": "Modo estudo ativo.",
    },
    "jogo": {
        "open": ["steam", "discord"],
        "close": ["vscode", "chrome"],
        "message": "Modo jogo ativo.",
    },
    "relaxar": {
        "open": ["spotify", "chrome"],
        "close": ["vscode"],
        "message": "Modo relaxar ativo.",
    },
}

def activate_profile(profile_name: str) -> str:
    name = profile_name.lower().strip()
    profile = PROFILES.get(name)
    if not profile:
        return f"Perfil '{profile_name}' não encontrado. Disponíveis: {', '.join(PROFILES.keys())}"

    results = []
    for app in profile.get("close", []):
        close_application(app)
    for app in profile.get("open", []):
        open_application(app)
        results.append(app)

    return profile["message"]

# ── System Monitor ────────────────────────────────────────────────────────────
def check_high_usage(cpu_threshold=85, ram_threshold=90) -> dict:
    """Verifica uso alto e sugere processo a matar."""
    import psutil
    cpu = psutil.cpu_percent(interval=1)
    ram = psutil.virtual_memory().percent
    alerts = []

    if cpu > cpu_threshold:
        # Top 3 processos por CPU
        procs = sorted(
            psutil.process_iter(["name", "pid", "cpu_percent"]),
            key=lambda p: p.info.get("cpu_percent", 0) or 0, reverse=True
        )[:3]
        names = [f"{p.info['name']} (PID {p.info['pid']})" for p in procs]
        alerts.append({"type": "cpu", "value": cpu, "top_procs": names})

    if ram > ram_threshold:
        procs = sorted(
            psutil.process_iter(["name", "pid", "memory_percent"]),
            key=lambda p: p.info.get("memory_percent", 0) or 0, reverse=True
        )[:3]
        names = [f"{p.info['name']} (PID {p.info['pid']})" for p in procs]
        alerts.append({"type": "ram", "value": ram, "top_procs": names})

    return {"cpu": cpu, "ram": ram, "alerts": alerts}

def kill_process(pid_or_name: str) -> str:
    import psutil
    try:
        try:
            pid = int(pid_or_name)
            p = psutil.Process(pid)
            name = p.name()
            p.kill()
            return f"Processo {name} (PID {pid}) encerrado."
        except ValueError:
            # É nome
            killed = []
            for proc in psutil.process_iter(["name", "pid"]):
                if pid_or_name.lower() in proc.info["name"].lower():
                    proc.kill()
                    killed.append(f"{proc.info['name']} ({proc.info['pid']})")
            return f"Encerrado: {', '.join(killed)}" if killed else f"Processo '{pid_or_name}' não encontrado."
    except Exception as e:
        return f"Erro: {e}"

# ── VS Code / Terminal ────────────────────────────────────────────────────────
def open_vscode_with_path(path: str = "") -> str:
    try:
        if path and os.path.exists(path):
            subprocess.Popen(["code", path])
            return f"VS Code: {path}"
        else:
            subprocess.Popen(["code"])
            return "VS Code aberto."
    except FileNotFoundError:
        for p in [
            r"C:\Users\%USERNAME%\AppData\Local\Programs\Microsoft VS Code\Code.exe",
            "/usr/bin/code", "/snap/bin/code"
        ]:
            expanded = os.path.expandvars(p)
            if os.path.exists(expanded):
                subprocess.Popen([expanded] + ([path] if path else []))
                return "VS Code aberto."
        return "VS Code não encontrado."
    except Exception as e:
        return f"Erro VS Code: {e}"

def open_terminal_with_command(command: str = "") -> str:
    try:
        if SYSTEM == "Windows":
            if command:
                subprocess.Popen(f'start cmd /K "{command}"', shell=True)
            else:
                subprocess.Popen("start cmd", shell=True)
        elif SYSTEM == "Darwin":
            if command:
                subprocess.Popen(["osascript", "-e", f'tell app "Terminal" to do script "{command}"'])
            else:
                subprocess.Popen(["open", "-a", "Terminal"])
        else:
            for term in ["gnome-terminal", "xterm", "konsole", "xfce4-terminal"]:
                try:
                    if command:
                        subprocess.Popen([term, "--", "bash", "-c", f"{command}; exec bash"])
                    else:
                        subprocess.Popen([term])
                    return "Terminal aberto."
                except FileNotFoundError:
                    continue
        return "Terminal aberto."
    except Exception as e:
        return f"Erro terminal: {e}"

def run_code_snippet(code: str, language: str = "python") -> dict:
    """Executa código e retorna output (sem abrir terminal externo)."""
    ext_map = {
        "python": (".py", [sys.executable]),
        "javascript": (".js", ["node"]),
        "js": (".js", ["node"]),
        "bash": (".sh", ["bash"]),
        "shell": (".sh", ["bash"]),
    }
    ext, runner = ext_map.get(language.lower(), (".py", [sys.executable]))
    try:
        with tempfile.NamedTemporaryFile(mode="w", suffix=ext, delete=False, prefix="jarvis_") as f:
            f.write(code)
            tmp = f.name
        result = subprocess.run(
            runner + [tmp], capture_output=True, text=True, timeout=15
        )
        os.unlink(tmp)
        return {
            "ok": result.returncode == 0,
            "stdout": result.stdout,
            "stderr": result.stderr,
            "code": result.returncode,
        }
    except subprocess.TimeoutExpired:
        return {"ok": False, "stdout": "", "stderr": "Timeout (15s)", "code": -1}
    except Exception as e:
        return {"ok": False, "stdout": "", "stderr": str(e), "code": -1}

def write_file_and_open_vscode(filename: str, code: str) -> str:
    desktop = Path.home() / "Desktop"
    if not desktop.exists():
        desktop = Path.home()
    filepath = desktop / filename
    filepath.write_text(code, encoding="utf-8")
    open_vscode_with_path(str(filepath))
    return f"Salvo em {filepath}"

# ── Screenshot ────────────────────────────────────────────────────────────────
def take_screenshot() -> str:
    try:
        import pyautogui
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = str(Path.home() / f"jarvis_screenshot_{ts}.png")
        pyautogui.screenshot(path)
        return path
    except Exception as e:
        return ""
