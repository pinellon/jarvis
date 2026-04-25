"""
app/obsidian.py — Integração com Obsidian como memória principal
J.A.R.V.I.S. v6.0

Cria, lê, edita e linka notas .md no vault do Obsidian.
Não depende de banco fechado — tudo é Markdown local.
"""

import os
import re
from pathlib import Path
from datetime import datetime
from app.logger import get_logger
from app.config_loader import get

log = get_logger("obsidian")

# ── Vault path ────────────────────────────────────────────────────────────────
def get_vault() -> Path:
    vault = get("obsidian", "vault_path", "")
    if vault:
        p = Path(vault).expanduser()
        if p.exists():
            return p
    # Tenta caminhos comuns
    candidates = [
        Path.home() / "Obsidian",
        Path.home() / "Documents" / "Obsidian",
        Path.home() / "OneDrive" / "Obsidian",
        Path.home() / "Desktop" / "Obsidian",
    ]
    for c in candidates:
        if c.exists():
            return c
    # Fallback: cria pasta local
    fallback = Path.home() / "JarvisVault"
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback

def _jarvis_root() -> Path:
    root = get_vault() / "Jarvis"
    root.mkdir(parents=True, exist_ok=True)
    return root

def _folder(name: str) -> Path:
    p = _jarvis_root() / name
    p.mkdir(parents=True, exist_ok=True)
    return p

# ── Pastas padrão ─────────────────────────────────────────────────────────────
FOLDERS = ["Inbox", "Memorias", "Projetos", "Comandos",
           "Conversas", "Screenshots", "Ideias", "Logs"]

def ensure_structure():
    """Garante que a estrutura de pastas existe."""
    for f in FOLDERS:
        _folder(f)

# ── CRUD ──────────────────────────────────────────────────────────────────────

def create_note(title: str, content: str, folder: str = "Inbox",
                tags: list | str = None) -> str:
    """Cria uma nota .md no Obsidian."""
    ensure_structure()
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(",") if t.strip()]
    tags = tags or []

    # Nome de arquivo seguro
    date_str = datetime.now().strftime("%Y-%m-%d")
    safe_name = re.sub(r'[^\w\s-]', '', title).strip().replace(" ", "_")
    filename = f"{date_str}_{safe_name}.md"
    path = _folder(folder) / filename

    tag_line = " ".join([f"#{t}" for t in tags]) if tags else ""
    front_matter = f"""---
title: {title}
date: {datetime.now().strftime("%Y-%m-%d %H:%M")}
tags: [{", ".join(tags)}]
source: jarvis
---
"""
    body = f"""# {title}

{f"*Tags: {tag_line}*" if tag_line else ""}

{content}

---
*Criado pelo J.A.R.V.I.S. em {datetime.now().strftime("%d/%m/%Y às %H:%M")}*
"""
    path.write_text(front_matter + body, encoding="utf-8")
    log.info(f"Nota criada: {path}")
    return f"Nota salva: {folder}/{filename}"


def read_note(title_or_path: str) -> str:
    """Lê uma nota pelo título ou caminho."""
    root = _jarvis_root()
    # Busca por título aproximado
    query = title_or_path.lower().replace(" ", "_")
    for f in root.rglob("*.md"):
        if query in f.stem.lower() or query in f.name.lower():
            content = f.read_text(encoding="utf-8")
            return content[:2000]  # limita para não explodir o contexto
    return f"Nota '{title_or_path}' não encontrada no vault."


def search_notes(query: str, max_results: int = 5) -> list[dict]:
    """Busca full-text nas notas do Jarvis."""
    root = _jarvis_root()
    results = []
    q = query.lower()
    for f in root.rglob("*.md"):
        try:
            content = f.read_text(encoding="utf-8")
            if q in content.lower():
                # Encontra trecho relevante
                idx = content.lower().find(q)
                snippet = content[max(0, idx-50):idx+150].strip()
                results.append({
                    "file": str(f.relative_to(get_vault())),
                    "title": f.stem,
                    "snippet": snippet,
                })
                if len(results) >= max_results:
                    break
        except Exception:
            pass
    return results


def save_conversation_summary(summary: str, tags: list = None) -> str:
    """Salva um resumo de conversa importante."""
    return create_note(
        title=f"Conversa {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        content=summary,
        folder="Conversas",
        tags=(tags or []) + ["conversa", "jarvis"],
    )


def save_screen_analysis(analysis: str, screenshot_path: str = "") -> str:
    """Salva análise de tela com link para o screenshot."""
    content = analysis
    if screenshot_path:
        content += f"\n\n![[{Path(screenshot_path).name}]]"
    return create_note(
        title=f"Tela {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        content=content,
        folder="Screenshots",
        tags=["tela", "análise", "jarvis"],
    )


def daily_note() -> str:
    """Cria ou retorna nota diária."""
    date_str = datetime.now().strftime("%Y-%m-%d")
    path = _folder("Logs") / f"{date_str}.md"
    if not path.exists():
        path.write_text(
            f"# Diário — {datetime.now().strftime('%d/%m/%Y')}\n\n"
            f"## Ações do Jarvis\n\n"
            f"## Notas Rápidas\n\n",
            encoding="utf-8"
        )
    return str(path)


def append_to_daily(line: str):
    """Adiciona linha à nota diária (log de ações)."""
    path = Path(daily_note())
    try:
        content = path.read_text(encoding="utf-8")
        ts = datetime.now().strftime("%H:%M")
        content += f"- [{ts}] {line}\n"
        path.write_text(content, encoding="utf-8")
    except Exception as e:
        log.error(f"Erro ao appender nota diária: {e}")


def list_recent(n: int = 10) -> list[dict]:
    """Lista as N notas mais recentes."""
    root = _jarvis_root()
    files = sorted(root.rglob("*.md"), key=lambda f: f.stat().st_mtime, reverse=True)
    result = []
    for f in files[:n]:
        result.append({
            "file": str(f.relative_to(get_vault())),
            "title": f.stem,
            "modified": datetime.fromtimestamp(f.stat().st_mtime).strftime("%d/%m %H:%M"),
        })
    return result


def get_vault_path() -> str:
    return str(get_vault())
