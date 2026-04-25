"""
app/intent_router.py — Roteador de intenção: frase → JSON estruturado → ferramenta
J.A.R.V.I.S. v6.0

Transforma linguagem natural em:
{
  "action": "spotify.play",
  "params": {"query": "Eminem"},
  "risk": "medium",
  "needs_confirmation": false,
  "raw_intent": "música"
}

Sem if/elif por palavra-chave. A IA entende intenção.
"""

import json
import re
import os
from openai import OpenAI
from app.config_loader import get
from app.logger import get_logger
from app.permissions import get_risk, needs_confirmation, ACTION_RISK

log = get_logger("intent_router")
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY", ""))

# ── Schema de todas as ferramentas disponíveis ────────────────────────────────
TOOLS_SCHEMA = """
Ferramentas disponíveis (use EXATAMENTE o nome no campo "action"):

COMUNICAÇÃO / INFORMAÇÃO (risco: low)
  chat                     → conversa geral, perguntas, explicações
  time                     → hora atual
  system.status            → CPU, RAM, disco

NOTAS / MEMÓRIA (risco: low-medium)
  note.save                → salvar nota rápida | params: {content, title?, tags?}
  note.list                → listar notas | params: {search?}
  note.export              → exportar notas | params: {format: "md"|"txt"}
  obsidian.create          → criar nota no Obsidian | params: {title, content, folder?, tags?}
  obsidian.read            → ler nota do Obsidian | params: {title_or_path}
  reminder.add             → lembrete com timer | params: {message, minutes}
  reminder.list            → listar lembretes ativos

APPS / SISTEMA (risco: medium)
  app.open                 → abrir app | params: {app: "chrome"|"vscode"|"spotify"...}
  app.close                → fechar app | params: {app}
  browser.open             → abrir site | params: {url}
  profile.activate         → perfil ambiente | params: {profile: "trabalho"|"foco"|"estudo"|"jogo"|"relaxar"}

MÍDIA (risco: medium)
  spotify.play             → tocar música | params: {query}
  spotify.pause            → pausar Spotify
  youtube.search           → buscar no YouTube | params: {query}

WEB (risco: low)
  web.search               → pesquisar na internet | params: {query}

CLIPBOARD (risco: medium)
  clipboard.read           → ler clipboard
  clipboard.process        → processar/analisar clipboard | params: {instruction?}

TELA / VISÃO (risco: high)
  screen.capture           → screenshot + análise GPT-4o | params: {question?}
  screen.watch             → ativar watch mode | params: {interval_seconds?}

PROCESSOS (risco: high)
  process.kill             → encerrar processo | params: {target: "nome ou PID"}

GIT (risco: high)
  git.status               → ver status do repositório
  git.diff                 → ver diferenças
  git.commit               → commit | params: {message?}
  git.push                 → push para remoto
  git.pull                 → pull do remoto
  git.branch               → criar/listar branches | params: {name?}
  git.log                  → histórico de commits

VS CODE (risco: high)
  vscode.open              → abrir projeto/arquivo | params: {path?}
  vscode.create_file       → criar arquivo | params: {filename, content?}

CÓDIGO (risco: critical)
  code.run                 → executar código | params: {code, language: "python"|"javascript"|"bash"}

MODO GAMER (risco: medium)
  gamer.toggle             → ativar/desativar modo gamer
"""

CLASSIFIER_PROMPT = f"""Você é o roteador de intenção do J.A.R.V.I.S.

Dado um comando em português, retorne APENAS um JSON com este formato exato:
{{
  "action": "<ferramenta>",
  "params": {{}},
  "raw_intent": "<descrição curta do que o usuário quer>"
}}

{TOOLS_SCHEMA}

REGRAS:
- Use "chat" quando nenhuma ferramenta específica se aplica (confidence < 70%)
- Extraia parâmetros com precisão. Exemplo: "toca Eminem" → {{"query": "Eminem"}}
- Para "git.commit", extraia a mensagem após palavras como "commit", "salva", "registra"
- Para "obsidian.create", tente extrair título e conteúdo separados
- Nunca inclua markdown, nunca adicione texto fora do JSON
- Se o comando for ambíguo mas claramente uma ação, escolha a mais provável

EXEMPLOS:
"toca Eminem no Spotify" → {{"action":"spotify.play","params":{{"query":"Eminem"}},"raw_intent":"tocar música"}}
"pesquisa Felipe Neto no YouTube" → {{"action":"youtube.search","params":{{"query":"Felipe Neto"}},"raw_intent":"buscar YouTube"}}
"abre o VS Code" → {{"action":"app.open","params":{{"app":"vscode"}},"raw_intent":"abrir app"}}
"fecha o chrome" → {{"action":"app.close","params":{{"app":"chrome"}},"raw_intent":"fechar app"}}
"commit salvar progresso" → {{"action":"git.commit","params":{{"message":"salvar progresso"}},"raw_intent":"git commit"}}
"mata o processo discord" → {{"action":"process.kill","params":{{"target":"discord"}},"raw_intent":"encerrar processo"}}
"modo jogo" → {{"action":"profile.activate","params":{{"profile":"jogo"}},"raw_intent":"ativar perfil"}}
"salva no Obsidian ideia de app de clima" → {{"action":"obsidian.create","params":{{"title":"Ideia app de clima","content":"ideia de app de clima","folder":"Ideias"}},"raw_intent":"salvar no Obsidian"}}
"executa python print(42)" → {{"action":"code.run","params":{{"code":"print(42)","language":"python"}},"raw_intent":"executar código"}}
"que horas são" → {{"action":"time","params":{{}},"raw_intent":"hora atual"}}
"como você está?" → {{"action":"chat","params":{{}},"raw_intent":"conversa"}}"""


def route(user_text: str) -> dict:
    """
    Converte texto em JSON de intenção estruturado.
    Sempre retorna dict com: action, params, risk, needs_confirmation, raw_intent
    """
    # Respostas locais ultra-rápidas (sem chamar API)
    t = user_text.lower().strip()
    if any(x in t for x in ["que horas", "horas são", "hora atual", "que hora"]):
        return _build("time", {}, "hora atual")
    if any(x in t for x in ["status do sistema", "cpu", "ram", "memória do sistema"]):
        return _build("system.status", {}, "status sistema")

    # Classifica via IA
    try:
        resp = client.chat.completions.create(
            model=get("ai", "model", "gpt-4o-mini"),
            messages=[
                {"role": "system", "content": CLASSIFIER_PROMPT},
                {"role": "user",   "content": user_text},
            ],
            max_tokens=250,
            temperature=0.05,
        )
        raw = resp.choices[0].message.content.strip()
        raw = re.sub(r"```json|```", "", raw).strip()
        data = json.loads(raw)
        action = data.get("action", "chat")
        params = data.get("params", {})
        raw_intent = data.get("raw_intent", "")
        result = _build(action, params, raw_intent)
        log.info(f"[ROUTE] '{user_text[:60]}' → {action} | risk={result['risk']}")
        return result
    except Exception as e:
        log.error(f"[ROUTE] Falha na classificação: {e}")
        return _build("chat", {}, "fallback")


def _build(action: str, params: dict, raw_intent: str) -> dict:
    risk = get_risk(action)
    confirm = needs_confirmation(action)
    return {
        "action": action,
        "params": params,
        "risk": risk.value,
        "needs_confirmation": confirm,
        "raw_intent": raw_intent,
    }
