#!/usr/bin/env python3
"""
J.A.R.V.I.S. Desktop AI v7.0 — Quantum Core
Autor: Nicolas Pinello

Assistente de voz completo:
- Abre qualquer site no Chrome por comando de voz
- Integração profunda com VSCode
- Controle total do sistema
- IA GPT-4o-mini como cérebro
"""

import os
import sys
import threading
import time
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).parent
sys.path.insert(0, str(BASE_DIR))

REQUIRED = [
    "openai", "SpeechRecognition", "pyaudio", "pywebview",
    "python-dotenv", "pyautogui", "psutil", "requests",
    "pillow", "pyperclip", "pyyaml",
]


def self_repair():
    import importlib
    pkg_map = {
        "SpeechRecognition": "speech_recognition",
        "python-dotenv": "dotenv",
        "pywebview": "webview",
        "pyautogui": "pyautogui",
        "pillow": "PIL",
        "pyyaml": "yaml",
    }
    missing = []
    for pkg in REQUIRED:
        name = pkg_map.get(pkg, pkg.replace("-", "_").lower())
        try:
            importlib.import_module(name)
        except ImportError:
            missing.append(pkg)
    if missing:
        print(f"\n🔧 AUTO-REPAIR: Instalando {missing}")
        import subprocess
        subprocess.run([sys.executable, "-m", "pip", "install", "-q"] + missing, check=False)
        print("✅ Concluído. Reiniciando...")
        os.execv(sys.executable, [sys.executable] + sys.argv)


def check_api():
    key = os.getenv("OPENAI_API_KEY", "")
    if not key or key == "sua_chave_aqui":
        print("\n⚠️  Configure OPENAI_API_KEY no arquivo .env\n")
        return False
    return True


def start_jarvis():
    print("\n" + "═" * 60)
    print("  J.A.R.V.I.S. — AI Desktop v7.0  |  QUANTUM CORE")
    print("═" * 60)

    self_repair()
    api_ok = check_api()

    from app.logger import get_logger, info as log_info
    log = get_logger("main")
    log_info("J.A.R.V.I.S. v7.0 inicializando...")

    from app.memory import init_db
    from app.bridge import add_log
    init_db()
    add_log("sistema", "⚡ J.A.R.V.I.S. v7.0 — Quantum Core inicializado.")

    # Scheduler
    try:
        from app import scheduler
        scheduler.start()
        add_log("agenda", "⏰ Scheduler online.")
    except Exception as e:
        add_log("sistema", f"⚠️ Scheduler: {e}")

    # Modo gamer
    try:
        from app.gamer import start_auto_detect
        start_auto_detect()
        add_log("sistema", "🎮 Detecção de jogos ativa.")
    except Exception as e:
        add_log("sistema", f"⚠️ Gamer detect: {e}")

    # Saudação
    if api_ok:
        try:
            from app.voice import speak_async
            def greeting():
                time.sleep(2)
                speak_async("J.A.R.V.I.S. versão sete ponto zero. Sistemas online. Pronto para receber ordens, senhor.")
            threading.Thread(target=greeting, daemon=True).start()
        except Exception as e:
            add_log("sistema", f"Voz indisponível: {e}")

    # Listener de voz
    try:
        from app.listener import ContinuousListener
        listener = ContinuousListener()
        threading.Thread(target=listener.run_forever, daemon=True).start()
        add_log("sistema", "🎙️ Listener de voz ativo. Diga 'Jarvis' para começar.")
    except Exception as e:
        add_log("sistema", f"⚠️ Microfone: {e}")

    # Interface web
    html_path = str(BASE_DIR / "web" / "index.html")
    try:
        import webview
        from app.bridge import JarvisAPI
        from app.config_loader import get
        api = JarvisAPI()
        window = webview.create_window(
            title="J.A.R.V.I.S. — Quantum Core v7.0",
            url=html_path,
            js_api=api,
            width=get("ui", "width", 1400),
            height=get("ui", "height", 860),
            min_size=(get("ui", "min_width", 1000), get("ui", "min_height", 650)),
            resizable=True,
            background_color="#000008",
            frameless=False,
        )
        webview.start(debug=False, http_server=False)
    except ImportError:
        print("\n❌ pywebview não instalado. Execute: pip install pywebview\n")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Erro interface: {e}")
        sys.exit(1)


if __name__ == "__main__":
    start_jarvis()
