"""
app/vscode_bridge.py — Integração profunda com VSCode
J.A.R.V.I.S. v7.0

Controla VSCode via CLI e pyautogui:
- Abrir pastas e arquivos
- Criar novos arquivos
- Executar código no terminal integrado
- Instalar extensões
- Buscar no workspace
"""

import os
import re
import subprocess
import time
import platform
from pathlib import Path
from app.logger import get_logger

log = get_logger("vscode")
SYSTEM = platform.system()

# Caminhos possíveis do executável 'code'
CODE_PATHS = [
    "code",  # No PATH
    r"C:\Users\%USERNAME%\AppData\Local\Programs\Microsoft VS Code\Code.exe",
    r"C:\Program Files\Microsoft VS Code\Code.exe",
    "/usr/bin/code",
    "/snap/bin/code",
    "/usr/local/bin/code",
    "/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code",
]


def _find_code() -> str:
    """Encontra o executável do VSCode."""
    import shutil
    if shutil.which("code"):
        return "code"
    for path in CODE_PATHS[1:]:
        expanded = os.path.expandvars(path)
        if os.path.exists(expanded):
            return expanded
    return "code"


CODE_EXE = _find_code()


def _run_code(*args, wait: bool = False) -> tuple[bool, str]:
    """Executa comando VSCode CLI."""
    try:
        cmd = [CODE_EXE] + list(args)
        if wait:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            return result.returncode == 0, result.stdout.strip() or result.stderr.strip()
        else:
            subprocess.Popen(cmd, shell=(SYSTEM == "Windows"))
            return True, ""
    except FileNotFoundError:
        return False, "VSCode não encontrado. Certifique-se de que 'code' está no PATH."
    except Exception as e:
        return False, str(e)


def open_vscode(path: str = "") -> str:
    """Abre VSCode, opcionalmente com uma pasta ou arquivo."""
    if path:
        path_expanded = os.path.expandvars(os.path.expanduser(path))
        ok, msg = _run_code(path_expanded)
        if ok:
            return f"VSCode aberto: {path_expanded}"
        return f"Erro: {msg}"
    ok, msg = _run_code()
    return "VSCode aberto." if ok else f"Erro: {msg}"


def open_folder(folder_path: str) -> str:
    """Abre uma pasta no VSCode."""
    path = os.path.expandvars(os.path.expanduser(folder_path))
    
    # Se não for caminho absoluto, tenta encontrar em locais comuns
    if not os.path.isabs(path):
        search_dirs = [
            Path.home() / "Desktop",
            Path.home() / "Documents",
            Path.home() / "Projects",
            Path.home() / "OneDrive",
            Path.home() / "OneDrive" / "Apps",
            Path("C:/") / "projetos",
            Path("C:/") / "projects",
            Path.home(),
        ]
        for base in search_dirs:
            candidate = base / folder_path
            if candidate.exists():
                path = str(candidate)
                break

    ok, msg = _run_code(path)
    if ok:
        return f"VSCode aberto na pasta: {path}"
    return f"Pasta não encontrada: {folder_path}"


def new_file(filename: str, content: str = "", folder: str = "") -> str:
    """Cria um novo arquivo e abre no VSCode."""
    try:
        # Determina onde criar o arquivo
        if folder and os.path.exists(folder):
            base_dir = Path(folder)
        else:
            # Tenta encontrar workspace aberto — senão usa Desktop
            base_dir = Path.home() / "Desktop"
        
        filepath = base_dir / filename
        filepath.parent.mkdir(parents=True, exist_ok=True)
        filepath.write_text(content or _get_file_template(filename), encoding="utf-8")
        
        # Abre no VSCode
        _run_code(str(filepath))
        return f"Arquivo criado e aberto no VSCode: {filepath.name}"
    except Exception as e:
        return f"Erro ao criar arquivo: {e}"


def _get_file_template(filename: str) -> str:
    """Retorna template básico baseado na extensão do arquivo."""
    ext = Path(filename).suffix.lower()
    templates = {
        ".py": "# -*- coding: utf-8 -*-\n\n\ndef main():\n    pass\n\n\nif __name__ == '__main__':\n    main()\n",
        ".js": "// JavaScript\n\n",
        ".ts": "// TypeScript\n\n",
        ".html": "<!DOCTYPE html>\n<html lang='pt-BR'>\n<head>\n    <meta charset='UTF-8'>\n    <title>Página</title>\n</head>\n<body>\n    \n</body>\n</html>\n",
        ".css": "/* CSS */\n\n",
        ".json": "{\n  \n}\n",
        ".md": "# Título\n\n",
        ".sh": "#!/bin/bash\n\n",
        ".bat": "@echo off\n\n",
    }
    return templates.get(ext, "")


def run_in_terminal(command: str, new_terminal: bool = False) -> str:
    """
    Executa um comando no terminal integrado do VSCode via pyautogui.
    Estratégia: abre terminal integrado e digita o comando.
    """
    try:
        import pyautogui
        import pyperclip
        
        # Foca o VSCode (Windows)
        if SYSTEM == "Windows":
            subprocess.Popen(
                ["powershell", "-c",
                 "(Get-Process Code -ErrorAction SilentlyContinue | Select-Object -First 1).MainWindowHandle | "
                 "ForEach-Object { [void][System.Runtime.InteropServices.Marshal]::SetForegroundWindow($_) }"],
                capture_output=True
            )
            time.sleep(0.5)
        
        # Abre terminal integrado: Ctrl+` 
        pyautogui.hotkey("ctrl", "`")
        time.sleep(0.6)
        
        # Copia e cola o comando para evitar problemas de caracteres especiais
        pyperclip.copy(command)
        pyautogui.hotkey("ctrl", "v")
        time.sleep(0.2)
        pyautogui.press("enter")
        
        return f"Comando executado no terminal do VSCode: {command}"
    except ImportError:
        return _run_in_external_terminal(command)
    except Exception as e:
        log.error(f"Erro terminal VSCode: {e}")
        return _run_in_external_terminal(command)


def _run_in_external_terminal(command: str) -> str:
    """Fallback: executa em terminal externo."""
    try:
        if SYSTEM == "Windows":
            subprocess.Popen(f'start cmd /K "{command}"', shell=True)
        elif SYSTEM == "Darwin":
            subprocess.Popen(["open", "-a", "Terminal"])
        else:
            for term in ["gnome-terminal", "xterm", "konsole"]:
                try:
                    subprocess.Popen([term, "--", "bash", "-c", f"{command}; exec bash"])
                    break
                except FileNotFoundError:
                    continue
        return f"Comando aberto no terminal: {command}"
    except Exception as e:
        return f"Erro ao abrir terminal: {e}"


def install_extension(extension_id: str) -> str:
    """
    Instala uma extensão no VSCode.
    Aceita ID direto (ms-python.python) ou nome aproximado.
    """
    # Mapa de nomes populares → IDs
    EXTENSION_MAP = {
        "python": "ms-python.python",
        "pylance": "ms-python.vscode-pylance",
        "jupyter": "ms-toolsai.jupyter",
        "prettier": "esbenp.prettier-vscode",
        "eslint": "dbaeumer.vscode-eslint",
        "tailwind": "bradlc.vscode-tailwindcss",
        "gitlens": "eamodio.gitlens",
        "git lens": "eamodio.gitlens",
        "copilot": "github.copilot",
        "github copilot": "github.copilot",
        "docker": "ms-azuretools.vscode-docker",
        "rust": "rust-lang.rust-analyzer",
        "go": "golang.go",
        "java": "redhat.java",
        "c++": "ms-vscode.cpptools",
        "cpp": "ms-vscode.cpptools",
        "cmake": "ms-vscode.cmake-tools",
        "live share": "ms-vsliveshare.vsliveshare",
        "live server": "ritwickdey.liveserver",
        "auto rename tag": "formulahendry.auto-rename-tag",
        "bracket": "coenraads.bracket-pair-colorizer-2",
        "material icons": "pkief.material-icon-theme",
        "dracula": "dracula-theme.theme-dracula",
        "one dark": "zhuangtongfa.material-theme",
        "tokyo night": "enkia.tokyo-night",
        "remote ssh": "ms-vscode-remote.remote-ssh",
        "thunder client": "rangav.vscode-thunder-client",
        "rest client": "humao.rest-client",
        "path intellisense": "christian-kohler.path-intellisense",
        "error lens": "usernamehw.errorlens",
        "indent rainbow": "oderwat.indent-rainbow",
        "vim": "vscodevim.vim",
        "react": "dsznajder.es7-react-js-snippets",
        "vue": "vue.volar",
        "svelte": "svelte.svelte-vscode",
        "angular": "angular.ng-template",
        "emmet": "emmetio.emmet",
        "sql": "mtxr.sqltools",
        "mongodb": "mongodb.mongodb-vscode",
        "yaml": "redhat.vscode-yaml",
        "toml": "tamasfe.even-better-toml",
        "markdown": "yzhang.markdown-all-in-one",
        "spell check": "streetsidesoftware.code-spell-checker",
        "portuguese spell": "streetsidesoftware.code-spell-checker-portuguese-brazilian",
    }

    ext_id = extension_id.lower().strip()
    
    # Verifica se já é um ID completo (contém ponto)
    if "." in ext_id:
        final_id = ext_id
    else:
        final_id = EXTENSION_MAP.get(ext_id, ext_id)
    
    ok, msg = _run_code("--install-extension", final_id, "--force", wait=True)
    if ok or "successfully" in msg.lower() or "already installed" in msg.lower():
        return f"Extensão '{final_id}' instalada com sucesso."
    return f"Extensão '{final_id}': {msg or 'erro desconhecido'}"


def list_extensions() -> str:
    """Lista extensões instaladas."""
    ok, output = _run_code("--list-extensions", wait=True)
    if ok and output:
        lines = output.strip().split("\n")
        return f"Extensões instaladas ({len(lines)}):\n" + "\n".join(f"  • {l}" for l in lines[:20])
    return "Não foi possível listar extensões."


def open_settings() -> str:
    """Abre as configurações do VSCode."""
    ok, _ = _run_code("--command", "workbench.action.openSettings")
    return "Configurações do VSCode abertas." if ok else "Não foi possível abrir configurações."


def search_in_workspace(query: str) -> str:
    """Abre busca no workspace do VSCode."""
    try:
        import pyautogui
        pyautogui.hotkey("ctrl", "shift", "f")
        time.sleep(0.5)
        pyautogui.typewrite(query, interval=0.03)
        return f"Buscando '{query}' no workspace."
    except Exception as e:
        return f"Erro na busca: {e}"


def format_document() -> str:
    """Formata o documento atual no VSCode."""
    try:
        import pyautogui
        pyautogui.hotkey("shift", "alt", "f")
        return "Documento formatado."
    except Exception as e:
        return f"Erro ao formatar: {e}"


def save_all() -> str:
    """Salva todos os arquivos abertos."""
    try:
        import pyautogui
        pyautogui.hotkey("ctrl", "k", "s")
        return "Todos os arquivos salvos."
    except Exception as e:
        return f"Erro ao salvar: {e}"
