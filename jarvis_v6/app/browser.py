"""
app/browser.py — Motor de abertura de sites por voz
J.A.R.V.I.S. v7.0

Abre qualquer site: URL direta, nome popular, ou busca no Google.
Usa Chrome como browser padrão.
"""

import os
import re
import webbrowser
import subprocess
from app.logger import get_logger

log = get_logger("browser")

# ── Mapa completo de sites populares ──────────────────────────────────────────
SITE_MAP = {
    # Busca
    "google": "https://google.com",
    "bing": "https://bing.com",
    "duckduckgo": "https://duckduckgo.com",
    # Vídeo / Stream
    "youtube": "https://youtube.com",
    "twitch": "https://twitch.tv",
    "netflix": "https://netflix.com",
    "prime": "https://primevideo.com",
    "prime video": "https://primevideo.com",
    "amazon prime": "https://primevideo.com",
    "disney": "https://disneyplus.com",
    "disney+": "https://disneyplus.com",
    "disney plus": "https://disneyplus.com",
    "hbo": "https://hbomax.com",
    "max": "https://hbomax.com",
    "globoplay": "https://globoplay.globo.com",
    "crunchyroll": "https://crunchyroll.com",
    "paramount": "https://paramountplus.com",
    "apple tv": "https://tv.apple.com",
    # Social
    "twitter": "https://twitter.com",
    "x": "https://x.com",
    "instagram": "https://instagram.com",
    "facebook": "https://facebook.com",
    "tiktok": "https://tiktok.com",
    "reddit": "https://reddit.com",
    "linkedin": "https://linkedin.com",
    "whatsapp": "https://web.whatsapp.com",
    "telegram web": "https://web.telegram.org",
    "discord": "https://discord.com/app",
    # Dev
    "github": "https://github.com",
    "gitlab": "https://gitlab.com",
    "stackoverflow": "https://stackoverflow.com",
    "stack overflow": "https://stackoverflow.com",
    "npm": "https://npmjs.com",
    "pypi": "https://pypi.org",
    "codesandbox": "https://codesandbox.io",
    "codepen": "https://codepen.io",
    "replit": "https://replit.com",
    "vercel": "https://vercel.com",
    "netlify": "https://netlify.com",
    "digitalocean": "https://digitalocean.com",
    "aws": "https://aws.amazon.com",
    "azure": "https://portal.azure.com",
    "gcp": "https://console.cloud.google.com",
    "google cloud": "https://console.cloud.google.com",
    "cloudflare": "https://dash.cloudflare.com",
    "docker hub": "https://hub.docker.com",
    "render": "https://render.com",
    # IA / Chat
    "chatgpt": "https://chat.openai.com",
    "openai": "https://chat.openai.com",
    "gemini": "https://gemini.google.com",
    "claude": "https://claude.ai",
    "copilot": "https://copilot.microsoft.com",
    "perplexity": "https://perplexity.ai",
    "hugging face": "https://huggingface.co",
    # Produtividade
    "gmail": "https://mail.google.com",
    "email": "https://mail.google.com",
    "outlook": "https://outlook.live.com",
    "calendar": "https://calendar.google.com",
    "google drive": "https://drive.google.com",
    "drive": "https://drive.google.com",
    "docs": "https://docs.google.com",
    "google docs": "https://docs.google.com",
    "sheets": "https://sheets.google.com",
    "slides": "https://slides.google.com",
    "notion": "https://notion.so",
    "trello": "https://trello.com",
    "asana": "https://app.asana.com",
    "figma": "https://figma.com",
    "canva": "https://canva.com",
    "miro": "https://miro.com",
    "jira": "https://jira.atlassian.com",
    "confluence": "https://confluence.atlassian.com",
    # Música
    "spotify": "https://open.spotify.com",
    "deezer": "https://deezer.com",
    "soundcloud": "https://soundcloud.com",
    "apple music": "https://music.apple.com",
    # Compras
    "amazon": "https://amazon.com.br",
    "mercado livre": "https://mercadolivre.com.br",
    "shopee": "https://shopee.com.br",
    "aliexpress": "https://aliexpress.com",
    "ebay": "https://ebay.com",
    # News / Info
    "wikipedia": "https://wikipedia.org",
    "g1": "https://g1.globo.com",
    "uol": "https://uol.com.br",
    "terra": "https://terra.com.br",
    "techcrunch": "https://techcrunch.com",
    "hacker news": "https://news.ycombinator.com",
}

# ── Regex para detectar URL direta ────────────────────────────────────────────
URL_PATTERN = re.compile(
    r"(?:https?://)?(?:www\.)?"
    r"([a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.[a-zA-Z]{2,})"
    r"(?:/[^\s]*)?"
)

CHROME_PATHS = [
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "google-chrome",
    "google-chrome-stable",
    "chromium-browser",
]


def _get_chrome_path() -> str | None:
    """Encontra o executável do Chrome."""
    import shutil
    for path in CHROME_PATHS:
        if os.path.exists(path):
            return path
    for cmd in ["google-chrome", "google-chrome-stable", "chromium"]:
        if shutil.which(cmd):
            return cmd
    return None


def open_in_chrome(url: str) -> bool:
    """Abre URL no Chrome. Retorna True se abriu no Chrome, False se usou browser padrão."""
    chrome = _get_chrome_path()
    if chrome:
        try:
            subprocess.Popen([chrome, url])
            log.info(f"Chrome abriu: {url}")
            return True
        except Exception as e:
            log.warning(f"Falha Chrome: {e}. Usando browser padrão.")
    webbrowser.open(url)
    return False


def open_site(query: str) -> str:
    """
    Abre site baseado em nome popular ou URL direta.
    
    Exemplos:
        "youtube" → https://youtube.com
        "github.com/openai" → abre diretamente
        "python tutorial" → busca no Google
    """
    query_clean = query.lower().strip()
    
    # Remove prefixos de comando de voz
    for prefix in [
        "abre o site", "abre o", "abre a", "abre", "vai para", "vai pra",
        "acessa", "acesse", "entra no", "entra na", "abrir o", "abrir a",
        "open", "go to", "navigate to"
    ]:
        if query_clean.startswith(prefix + " "):
            query_clean = query_clean[len(prefix):].strip()
            break

    # 1. Verifica mapa de nomes populares
    if query_clean in SITE_MAP:
        url = SITE_MAP[query_clean]
        open_in_chrome(url)
        return f"Abrindo {query_clean.title()} no Chrome."

    # 2. Verifica se é URL direta (com ou sem https://)
    url_match = URL_PATTERN.match(query_clean)
    if url_match:
        url = query_clean if query_clean.startswith("http") else f"https://{query_clean}"
        open_in_chrome(url)
        return f"Abrindo {url} no Chrome."

    # 3. Busca parcial no mapa (ex: "you" → youtube)
    for key, url in SITE_MAP.items():
        if query_clean in key or key in query_clean:
            open_in_chrome(url)
            return f"Abrindo {key.title()} no Chrome."

    # 4. Fallback: busca no Google
    search_url = f"https://www.google.com/search?q={query_clean.replace(' ', '+')}"
    open_in_chrome(search_url)
    return f"Pesquisando '{query_clean}' no Google."


def search_google(query: str) -> str:
    """Busca no Google via Chrome."""
    url = f"https://www.google.com/search?q={query.replace(' ', '+')}"
    open_in_chrome(url)
    return f"Pesquisando no Google: {query}"


def open_youtube_search(query: str) -> str:
    """Busca no YouTube via Chrome."""
    url = f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}"
    open_in_chrome(url)
    return f"Buscando no YouTube: {query}"


def open_spotify_search(query: str) -> str:
    """Abre Spotify (app ou web) com busca."""
    # Tenta abrir pelo protocolo nativo do app
    try:
        import subprocess
        subprocess.Popen(f"spotify:search:{query.replace(' ', '%20')}", shell=True)
        return f"Spotify: {query}"
    except Exception:
        pass
    # Fallback: web
    url = f"https://open.spotify.com/search/{query.replace(' ', '%20')}"
    open_in_chrome(url)
    return f"Spotify Web: {query}"
