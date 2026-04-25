"""
app/tools/web.py — Ferramentas de busca web reais
J.A.R.V.I.S. v6.0

Separa claramente:
- web.search   → busca real (DuckDuckGo, fallback Google)
- web.open     → abre URL no navegador
- web.summarize_url → resume uma página
- youtube.search    → busca no YouTube
- github.search     → busca no GitHub
"""

import webbrowser
import urllib.parse
import os
import requests
from app.logger import get_logger

log = get_logger("web")


def search_web(query: str) -> dict:
    """
    Busca real via DuckDuckGo Instant Answer API (sem chave).
    Fallback: abre no navegador.
    """
    try:
        url = "https://api.duckduckgo.com/"
        resp = requests.get(url, params={
            "q": query, "format": "json", "no_redirect": 1,
            "no_html": 1, "skip_disambig": 1,
        }, timeout=8)
        data = resp.json()

        abstract = data.get("AbstractText", "")
        abstract_url = data.get("AbstractURL", "")
        answer = data.get("Answer", "")

        if answer:
            return {"ok": True, "resumo": answer, "fonte_url": abstract_url, "tipo": "answer"}
        if abstract:
            return {"ok": True, "resumo": abstract[:500], "fonte_url": abstract_url, "tipo": "abstract"}

        # Sem resultado direto — abre navegador
        search_url = f"https://duckduckgo.com/?q={urllib.parse.quote(query)}"
        webbrowser.open(search_url)
        return {"ok": True, "resumo": f"Abri a busca por '{query}' no navegador.", "fonte_url": search_url, "tipo": "browser"}

    except Exception as e:
        log.error(f"web.search falhou: {e}")
        search_url = f"https://google.com/search?q={urllib.parse.quote(query)}"
        webbrowser.open(search_url)
        return {"ok": True, "resumo": f"Abri '{query}' no Google.", "fonte_url": search_url, "tipo": "fallback"}


def summarize_url(url: str, max_chars: int = 800) -> dict:
    """Resume o conteúdo de uma URL via IA."""
    try:
        from openai import OpenAI
        from app.config_loader import get

        resp = requests.get(url, timeout=10, headers={"User-Agent": "Mozilla/5.0"})
        from html.parser import HTMLParser

        class _Strip(HTMLParser):
            def __init__(self):
                super().__init__()
                self.text = []
                self._skip = False
            def handle_starttag(self, tag, _):
                if tag in ("script", "style", "nav", "footer"):
                    self._skip = True
            def handle_endtag(self, tag):
                if tag in ("script", "style", "nav", "footer"):
                    self._skip = False
            def handle_data(self, data):
                if not self._skip and data.strip():
                    self.text.append(data.strip())

        parser = _Strip()
        parser.feed(resp.text)
        raw = " ".join(parser.text)[:3000]

        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY", ""))
        ai = client.chat.completions.create(
            model=get("ai", "model", "gpt-4o-mini"),
            messages=[
                {"role": "system", "content": "Resuma o conteúdo desta página em português, de forma clara e objetiva, em até 200 palavras."},
                {"role": "user", "content": raw},
            ],
            max_tokens=300,
        )
        summary = ai.choices[0].message.content.strip()
        return {"ok": True, "resumo": summary, "fonte_url": url}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def open_url(url: str) -> str:
    if not url.startswith("http"):
        url = "https://" + url
    webbrowser.open(url)
    return f"Abrindo: {url}"


def youtube_search(query: str) -> str:
    url = f"https://www.youtube.com/results?search_query={urllib.parse.quote(query)}"
    webbrowser.open(url)
    return f"YouTube: buscando '{query}'"


def github_search(query: str) -> str:
    url = f"https://github.com/search?q={urllib.parse.quote(query)}&type=repositories"
    webbrowser.open(url)
    return f"GitHub: buscando '{query}'"


def docs_search(query: str, tech: str = "") -> str:
    urls = {
        "python": f"https://docs.python.org/3/search.html?q={urllib.parse.quote(query)}",
        "mdn": f"https://developer.mozilla.org/en-US/search?q={urllib.parse.quote(query)}",
        "react": f"https://react.dev/search?q={urllib.parse.quote(query)}",
    }
    url = urls.get(tech.lower(), f"https://google.com/search?q={urllib.parse.quote(query + ' ' + tech + ' docs')}")
    webbrowser.open(url)
    return f"Docs: '{query}'"
