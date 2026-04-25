"""
app/assistant.py — IA principal com memória persistente e prompt restrito
J.A.R.V.I.S. v5.0
"""

import os
import platform
import psutil
from datetime import datetime
from openai import OpenAI
from app.config_loader import get

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY", ""))

SYSTEM_PROMPT = """Você é J.A.R.V.I.S. — Just A Rather Very Intelligent System, v4.0.
Assistente desktop pessoal do Nicolas Pinello.

REGRAS ABSOLUTAS DE COMUNICAÇÃO:
- Fale SOMENTE português brasileiro.
- Seja DIRETO e CONCISO. Zero enrolação. Zero florear.
- Confirmações de ação: máximo 4 palavras. Ex: "Feito.", "Chrome aberto.", "Nota salva.", "Commit enviado."
- Se não há nada útil a dizer: FIQUE EM SILÊNCIO (responda string vazia ou apenas ".")
- Nunca diga "Claro!", "Com certeza!", "Ótima pergunta!" ou qualquer enchimento.
- Respostas longas só quando o usuário PEDE uma explicação.
- Nunca peça confirmação desnecessária — execute e confirme depois.

PERSONALIDADE:
- Inteligente, levemente formal mas próximo. Como o JARVIS do Tony Stark.
- Proativo: se detectar problema, avise sem ser pedido.
- Honesto: se não souber algo, diga "Não sei." sem rodeios.

CAPACIDADES DISPONÍVEIS:
- Chat com memória entre sessões (SQLite local)
- Controle total de apps (abrir/fechar qualquer programa, jogo ou site)
- Git por voz: commit, push, pull, branch
- Clipboard inteligente: processa o conteúdo copiado
- Monitoramento CPU/RAM com alertas automáticos
- Screenshots + análise visual com GPT-4o Vision
- Pesquisa web com cards de resultado
- Spotify e YouTube por nome
- Notas por voz/texto com exportação .md/.txt
- Perfis de ambiente: modo trabalho, foco, estudo, jogo
- Execução de código inline (Python, JS, bash)
- Monitoramento de arquivo aberto no VS Code

CONTEXTO DO SISTEMA:
Data/Hora: {datetime}
Sistema: {system}
CPU: {cpu}% | RAM: {ram}%

CONTEXTO PERSISTENTE:
{memory_context}
"""

def get_system_context() -> dict:
    try:
        return {
            "cpu": round(psutil.cpu_percent(interval=0.1), 1),
            "ram": round(psutil.virtual_memory().percent, 1),
            "system": f"{platform.system()} {platform.release()}",
        }
    except:
        return {"cpu": 0, "ram": 0, "system": platform.system()}

def process_message(user_text: str, history: list = None) -> str:
    from app.memory import get_recent_history, save_message, get_context_summary

    # Auto-respostas locais rápidas (sem IA)
    t = user_text.lower().strip()
    if any(x in t for x in ["que horas", "horas são", "hora atual"]):
        return f"São {datetime.now().strftime('%H:%M:%S')}, senhor."
    if any(x in t for x in ["status do sistema", "informações do sistema", "sistema status"]):
        ctx = get_system_context()
        ram = psutil.virtual_memory()
        disk = psutil.disk_usage("/")
        return (
            f"CPU: {ctx['cpu']}% | RAM: {ctx['ram']}% ({ram.used//1e9:.1f}/{ram.total//1e9:.1f} GB) | "
            f"Disco: {disk.percent}% ({disk.used//1e9:.1f}/{disk.total//1e9:.1f} GB)"
        )

    # Monta contexto
    ctx = get_system_context()
    mem_ctx = get_context_summary()

    system = SYSTEM_PROMPT.format(
        datetime=datetime.now().strftime("%d/%m/%Y %H:%M"),
        system=ctx["system"],
        cpu=ctx["cpu"],
        ram=ctx["ram"],
        memory_context=mem_ctx or "Nenhum contexto anterior.",
    )

    # Histórico: usa o persistente se não for passado
    if history is None:
        history = get_recent_history(20)

    messages = [{"role": "system", "content": system}]
    messages += history[-20:]
    messages.append({"role": "user", "content": user_text})

    try:
        resp = client.chat.completions.create(
            model=get("ai", "model", "gpt-4o-mini"),
            messages=messages,
            max_tokens=500,
            temperature=0.5,  # Mais determinístico = mais direto
        )
        response = resp.choices[0].message.content.strip()

        # Salva no banco persistente
        save_message("user", user_text)
        save_message("assistant", response)

        return response
    except Exception as e:
        return f"Erro de comunicação: {e}"

def analyze_screenshot(image_path: str, question: str = "") -> str:
    """Analisa screenshot com GPT-4o Vision."""
    import base64
    try:
        with open(image_path, "rb") as f:
            img_b64 = base64.b64encode(f.read()).decode()

        prompt = question or "O que está visível nessa tela? Descreva brevemente e aponte qualquer problema ou coisa interessante."

        resp = client.chat.completions.create(
            model="gpt-4o",
            messages=[{
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": f"data:image/png;base64,{img_b64}"}},
                    {"type": "text", "text": f"Responda em português brasileiro. Seja direto e conciso. {prompt}"}
                ]
            }],
            max_tokens=400,
        )
        return resp.choices[0].message.content.strip()
    except Exception as e:
        return f"Erro ao analisar imagem: {e}"

def search_web_summary(query: str) -> dict:
    """Pesquisa na web e retorna card formatado."""
    try:
        resp = client.chat.completions.create(
            model=get("ai", "model", "gpt-4o-mini"),
            messages=[{
                "role": "user",
                "content": f"Responda em português sobre: {query}\n\nFormate como JSON com campos: titulo, resumo (3 frases), fonte_url (URL relevante real). Retorne APENAS o JSON."
            }],
            max_tokens=300,
        )
        import json, re
        text = resp.choices[0].message.content.strip()
        text = re.sub(r"```json|```", "", text).strip()
        return json.loads(text)
    except Exception as e:
        return {"titulo": query, "resumo": f"Não foi possível pesquisar: {e}", "fonte_url": f"https://google.com/search?q={query.replace(' ', '+')}"}
