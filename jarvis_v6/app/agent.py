"""
app/agent.py — Sistema de decisão automática v7.0
J.A.R.V.I.S. v7.0

Classifica intenção do usuário e despacha para o módulo correto.
"""

import json
import re
import os
from openai import OpenAI
from app.config_loader import get
from app.logger import get_logger

log = get_logger("agent")
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY", ""))

# ── Esquema de intenções ──────────────────────────────────────────────────────
INTENTS = {
    "chat":             "Conversa geral, perguntas, explicações, ajuda com código",
    "open_site":        "Abrir site, URL ou página web no Chrome",
    "open_app":         "Abrir aplicativo instalado (VSCode, Discord, Spotify, etc.)",
    "close_app":        "Fechar um aplicativo ou processo",
    "vscode_open":      "Abrir VSCode, abrir pasta ou arquivo no VSCode",
    "vscode_new_file":  "Criar novo arquivo e abrir no VSCode",
    "vscode_terminal":  "Executar comando no terminal do VSCode",
    "vscode_extension": "Instalar ou listar extensões do VSCode",
    "git":              "Executar comando git (commit, push, pull, branch, status, log)",
    "screenshot":       "Tirar screenshot e analisar a tela",
    "web_search":       "Pesquisar algo no Google",
    "youtube":          "Buscar vídeo no YouTube",
    "spotify":          "Buscar música no Spotify",
    "note":             "Salvar, listar ou exportar notas",
    "system_status":    "Ver status de CPU, RAM, disco",
    "kill_process":     "Encerrar processo do sistema",
    "profile":          "Ativar perfil (trabalho, foco, estudo, jogo, relaxar)",
    "code_run":         "Executar trecho de código Python/JS/Bash",
    "clipboard":        "Ler ou processar área de transferência",
    "time":             "Informar hora ou data atual",
    "volume":           "Ajustar volume do sistema",
    "schedule":         "Adicionar ou ver rotinas agendadas",
    "reminder":         "Criar lembrete rápido",
    "format_code":      "Formatar código no VSCode",
    "save_all":         "Salvar todos os arquivos no VSCode",
}

CLASSIFIER_SYSTEM = f"""Você é um classificador de intenção preciso para o assistente JARVIS.
Dado um comando em português (ou inglês), retorne APENAS um JSON:
{{
  "intent": "<uma das chaves abaixo>",
  "confidence": 0.0-1.0,
  "params": {{}}
}}

Intenções disponíveis:
{json.dumps(INTENTS, ensure_ascii=False, indent=2)}

Regras para extrair "params":
- "open_site": {{"query": "nome ou URL do site"}}
  - Ex: "abre o YouTube" → {{"query": "youtube"}}
  - Ex: "abre github.com/openai" → {{"query": "github.com/openai"}}
  - Ex: "vai para netflix" → {{"query": "netflix"}}
- "open_app": {{"app": "nome do app"}}
  - Ex: "abre o discord" → {{"app": "discord"}}
- "vscode_open": {{"path": "caminho opcional da pasta/arquivo"}}
  - Ex: "abre o VSCode na pasta projetos" → {{"path": "projetos"}}
  - Ex: "abre o VSCode" → {{"path": ""}}
- "vscode_new_file": {{"filename": "nome.ext", "content": ""}}
  - Ex: "cria um arquivo main.py" → {{"filename": "main.py"}}
- "vscode_terminal": {{"command": "comando a executar"}}
  - Ex: "roda o código" → {{"command": "python main.py"}}
  - Ex: "instala o requests" → {{"command": "pip install requests"}}
  - Ex: "inicia o servidor" → {{"command": "npm start"}}
- "vscode_extension": {{"action": "install/list", "extension": "nome da extensão"}}
  - Ex: "instala a extensão prettier" → {{"action": "install", "extension": "prettier"}}
- "git": {{"action": "commit/push/pull/status/log/branch", "args": "mensagem ou branch"}}
  - Ex: "faz commit salvar progresso" → {{"action": "commit", "args": "salvar progresso"}}
  - Ex: "faz push" → {{"action": "push", "args": ""}}
- "web_search": {{"query": "termo de busca"}}
- "youtube": {{"query": "termo de busca"}}
- "spotify": {{"query": "música ou artista"}}
- "note": {{"action": "save/list/export", "content": "conteúdo"}}
- "kill_process": {{"target": "nome do processo"}}
- "profile": {{"profile": "trabalho/foco/estudo/jogo/relaxar"}}
- "code_run": {{"language": "python/js/bash", "code": "código"}}
- "reminder": {{"text": "lembrete", "time": "horário"}}

Se confidence < 0.6, use "chat". Retorne SOMENTE o JSON, sem markdown."""


def classify_intent(user_text: str) -> dict:
    """Classifica a intenção do texto com IA."""
    try:
        resp = client.chat.completions.create(
            model=get("ai", "model", "gpt-4o-mini"),
            messages=[
                {"role": "system", "content": CLASSIFIER_SYSTEM},
                {"role": "user", "content": user_text},
            ],
            max_tokens=250,
            temperature=0.1,
        )
        raw = resp.choices[0].message.content.strip()
        raw = re.sub(r"```json|```", "", raw).strip()
        result = json.loads(raw)
        log.debug(f"Intent: {result}")
        return result
    except Exception as e:
        log.error(f"Falha ao classificar intent: {e}")
        return {"intent": "chat", "confidence": 0.5, "params": {}}


def dispatch(intent_result: dict, original_text: str) -> str | None:
    """
    Despacha a ação baseado na intenção.
    Retorna string com resposta, ou None para usar chat normal.
    """
    intent = intent_result.get("intent", "chat")
    params = intent_result.get("params", {})
    confidence = intent_result.get("confidence", 0.5)

    if confidence < 0.55 or intent == "chat":
        return None

    try:
        from app.bridge import add_log

        # ── Hora / Data ──────────────────────────────────────────────────────
        if intent == "time":
            from datetime import datetime
            now = datetime.now()
            return f"São {now.strftime('%H:%M')} de {now.strftime('%d/%m/%Y')}, senhor."

        # ── Abrir site / URL ─────────────────────────────────────────────────
        if intent == "open_site":
            from app.browser import open_site
            query = params.get("query", original_text)
            result = open_site(query)
            add_log("browser", result)
            return result

        # ── Busca web ────────────────────────────────────────────────────────
        if intent == "web_search":
            from app.browser import search_google
            query = params.get("query", original_text)
            result = search_google(query)
            add_log("browser", result)
            return result

        # ── YouTube ──────────────────────────────────────────────────────────
        if intent == "youtube":
            from app.browser import open_youtube_search
            query = params.get("query", "")
            if query:
                result = open_youtube_search(query)
                add_log("browser", result)
                return result
            return "O que deseja buscar no YouTube?"

        # ── Spotify ──────────────────────────────────────────────────────────
        if intent == "spotify":
            from app.browser import open_spotify_search
            query = params.get("query", "")
            if query:
                result = open_spotify_search(query)
                add_log("browser", result)
                return result
            return "O que deseja tocar no Spotify?"

        # ── Abrir app ────────────────────────────────────────────────────────
        if intent == "open_app":
            from app.automation import open_application
            app = params.get("app", "")
            if app:
                result = open_application(app)
                add_log("sistema", result)
                return result

        # ── Fechar app ───────────────────────────────────────────────────────
        if intent == "close_app":
            from app.automation import close_application
            app = params.get("app", "")
            if app:
                result = close_application(app)
                add_log("sistema", result)
                return result

        # ── VSCode: Abrir ────────────────────────────────────────────────────
        if intent == "vscode_open":
            from app.vscode_bridge import open_vscode, open_folder
            path = params.get("path", "").strip()
            if path:
                result = open_folder(path)
            else:
                result = open_vscode()
            add_log("vscode", result)
            return result

        # ── VSCode: Novo arquivo ─────────────────────────────────────────────
        if intent == "vscode_new_file":
            from app.vscode_bridge import new_file
            filename = params.get("filename", "novo_arquivo.py")
            content = params.get("content", "")
            result = new_file(filename, content)
            add_log("vscode", result)
            return result

        # ── VSCode: Terminal ─────────────────────────────────────────────────
        if intent == "vscode_terminal":
            from app.vscode_bridge import run_in_terminal
            command = params.get("command", "")
            if command:
                result = run_in_terminal(command)
                add_log("vscode", result)
                return result
            return "Qual comando deseja executar no terminal?"

        # ── VSCode: Extensão ─────────────────────────────────────────────────
        if intent == "vscode_extension":
            from app.vscode_bridge import install_extension, list_extensions
            action = params.get("action", "install")
            if action == "list":
                return list_extensions()
            ext = params.get("extension", "")
            if ext:
                result = install_extension(ext)
                add_log("vscode", result)
                return result
            return "Qual extensão deseja instalar?"

        # ── VSCode: Formatar ─────────────────────────────────────────────────
        if intent == "format_code":
            from app.vscode_bridge import format_document
            return format_document()

        # ── VSCode: Salvar tudo ──────────────────────────────────────────────
        if intent == "save_all":
            from app.vscode_bridge import save_all
            return save_all()

        # ── Git ──────────────────────────────────────────────────────────────
        if intent == "git":
            from app.automation import git_command
            action = params.get("action", "status")
            args = params.get("args", "")
            result = git_command(action, args)
            add_log("git", result)
            return result

        # ── Screenshot ───────────────────────────────────────────────────────
        if intent == "screenshot":
            from app.assistant import analyze_screenshot
            from app.automation import take_screenshot
            path = take_screenshot()
            if path:
                q = params.get("question", "")
                return analyze_screenshot(path, q)
            return "Falha na screenshot."

        # ── Notas ────────────────────────────────────────────────────────────
        if intent == "note":
            from app.memory import save_note, list_notes, export_notes
            action = params.get("action", "save")
            if action == "save":
                content = params.get("content", original_text)
                nid = save_note(content)
                return f"Nota #{nid} salva."
            elif action == "list":
                notes = list_notes()
                if not notes:
                    return "Nenhuma nota salva."
                return "\n".join([f"#{n['id']}: {n['content'][:60]}" for n in notes[:5]])
            elif action == "export":
                content = export_notes("md")
                return f"Notas exportadas ({len(content)} chars)."

        # ── Status do sistema ────────────────────────────────────────────────
        if intent == "system_status":
            import psutil
            cpu = psutil.cpu_percent(interval=0.5)
            ram = psutil.virtual_memory()
            disk = psutil.disk_usage("/")
            return (
                f"CPU: {cpu:.0f}% | RAM: {ram.percent:.0f}% "
                f"({ram.used/1e9:.1f}/{ram.total/1e9:.1f} GB) | "
                f"Disco: {disk.percent:.0f}%"
            )

        # ── Matar processo ───────────────────────────────────────────────────
        if intent == "kill_process":
            from app.automation import kill_process
            target = params.get("target", "")
            if target:
                return kill_process(target)

        # ── Perfil ───────────────────────────────────────────────────────────
        if intent == "profile":
            from app.automation import activate_profile
            profile = params.get("profile", "")
            if profile:
                return activate_profile(profile)

        # ── Executar código ──────────────────────────────────────────────────
        if intent == "code_run":
            from app.automation import run_code_snippet
            code = params.get("code", "")
            lang = params.get("language", "python")
            if code:
                result = run_code_snippet(code, lang)
                out = result.get("stdout", "").strip()
                err = result.get("stderr", "").strip()
                if result["ok"]:
                    return f"Output:\n{out}" if out else "Código executado."
                return f"Erro:\n{err}"

        # ── Clipboard ────────────────────────────────────────────────────────
        if intent == "clipboard":
            from app.automation import get_clipboard, process_clipboard
            action = params.get("action", "process")
            if action == "read":
                return get_clipboard()[:500] or "Clipboard vazio."
            return process_clipboard(params.get("instruction", ""))

        # ── Lembrete ─────────────────────────────────────────────────────────
        if intent == "reminder":
            text = params.get("text", original_text)
            t = params.get("time", "")
            from app.memory import save_note
            nid = save_note(f"[LEMBRETE {t}] {text}")
            return f"Lembrete criado: {text}" + (f" às {t}" if t else "")

    except Exception as e:
        log.error(f"Erro no dispatch intent={intent}: {e}", exc_info=True)

    return None  # fallback para chat normal
