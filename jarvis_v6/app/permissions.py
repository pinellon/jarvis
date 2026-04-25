"""
app/permissions.py — Sistema central de permissões e classificação de risco
J.A.R.V.I.S. v6.0

Toda ação passa por check_permission() antes de executar.
Nada crítico roda escondido.
"""

from enum import Enum
from typing import Callable
from app.logger import get_logger
from app.config_loader import get

log = get_logger("permissions")


class Risk(str, Enum):
    LOW      = "low"       # responder, notas, busca local
    MEDIUM   = "medium"    # abrir app, tocar música, clipboard
    HIGH     = "high"      # screenshot, kill process, git
    CRITICAL = "critical"  # executar código, terminal, apagar arquivo


# ── Mapa de ações → risco ─────────────────────────────────────────────────────
ACTION_RISK: dict[str, Risk] = {
    # LOW
    "chat":                  Risk.LOW,
    "note.save":             Risk.LOW,
    "note.list":             Risk.LOW,
    "note.export":           Risk.LOW,
    "web.search":            Risk.LOW,
    "system.status":         Risk.LOW,
    "obsidian.read":         Risk.LOW,
    "time":                  Risk.LOW,
    "reminder.add":          Risk.LOW,
    "reminder.list":         Risk.LOW,

    # MEDIUM
    "app.open":              Risk.MEDIUM,
    "app.close":             Risk.MEDIUM,
    "browser.open":          Risk.MEDIUM,
    "spotify.play":          Risk.MEDIUM,
    "spotify.pause":         Risk.MEDIUM,
    "youtube.search":        Risk.MEDIUM,
    "clipboard.read":        Risk.MEDIUM,
    "clipboard.process":     Risk.MEDIUM,
    "profile.activate":      Risk.MEDIUM,
    "obsidian.create":       Risk.MEDIUM,
    "obsidian.write":        Risk.MEDIUM,

    # HIGH
    "screen.capture":        Risk.HIGH,
    "screen.analyze":        Risk.HIGH,
    "screen.watch":          Risk.HIGH,
    "process.kill":          Risk.HIGH,
    "git.status":            Risk.HIGH,
    "git.diff":              Risk.HIGH,
    "git.commit":            Risk.HIGH,
    "git.push":              Risk.HIGH,
    "git.pull":              Risk.HIGH,
    "vscode.open":           Risk.HIGH,
    "vscode.create_file":    Risk.HIGH,

    # CRITICAL
    "code.run":              Risk.CRITICAL,
    "terminal.run":          Risk.CRITICAL,
    "file.delete":           Risk.CRITICAL,
    "file.overwrite":        Risk.CRITICAL,
    "package.install":       Risk.CRITICAL,
    "system.modify":         Risk.CRITICAL,
}

# Thresholds de auto-confirmação (via config)
_AUTO_CONFIRM_MAX: Risk = Risk.MEDIUM   # até MEDIUM roda sem perguntar


def get_risk(action: str) -> Risk:
    """Retorna o nível de risco de uma ação."""
    return ACTION_RISK.get(action, Risk.HIGH)  # desconhecido = HIGH por default


def needs_confirmation(action: str) -> bool:
    """Retorna True se a ação precisa de confirmação explícita."""
    risk = get_risk(action)
    threshold_str = get("security", "auto_confirm_max", "medium")
    try:
        threshold = Risk(threshold_str)
    except ValueError:
        threshold = Risk.MEDIUM

    # Converte para índice numérico
    order = [Risk.LOW, Risk.MEDIUM, Risk.HIGH, Risk.CRITICAL]
    return order.index(risk) > order.index(threshold)


def describe_action(action: str, params: dict) -> str:
    """Gera descrição legível da ação para mostrar ao usuário."""
    labels = {
        "app.open":          lambda p: f"Abrir: {p.get('app', '?')}",
        "app.close":         lambda p: f"Fechar: {p.get('app', '?')}",
        "process.kill":      lambda p: f"Encerrar processo: {p.get('target', '?')}",
        "git.commit":        lambda p: f"Git commit: \"{p.get('message', '...')}\"",
        "git.push":          lambda p: "Git push (envia código para remoto)",
        "git.pull":          lambda p: "Git pull",
        "code.run":          lambda p: f"Executar {p.get('language','código')}: {str(p.get('code',''))[:60]}...",
        "terminal.run":      lambda p: f"Terminal: {p.get('command','?')}",
        "file.delete":       lambda p: f"APAGAR: {p.get('path','?')}",
        "screen.capture":    lambda p: "Tirar screenshot da tela",
        "screen.watch":      lambda p: "Ativar monitoramento contínuo da tela",
        "package.install":   lambda p: f"Instalar pacote: {p.get('package','?')}",
        "obsidian.create":   lambda p: f"Criar nota: {p.get('title','?')}",
        "spotify.play":      lambda p: f"Tocar no Spotify: {p.get('query','?')}",
        "youtube.search":    lambda p: f"Buscar no YouTube: {p.get('query','?')}",
    }
    fn = labels.get(action)
    if fn:
        return fn(params)
    return f"{action} {params}"


def check_permission(action: str, params: dict, callback: Callable) -> dict:
    """
    Ponto central de checagem.
    Retorna:
      {"ok": True, "result": ...}           → executou direto
      {"ok": False, "confirm": True,
       "token": "...", "description": "..."}  → precisa confirmação
      {"ok": False, "blocked": True}         → bloqueado
    """
    risk = get_risk(action)
    description = describe_action(action, params)
    log.info(f"[PERM] {action} | risk={risk.value} | {description}")

    if needs_confirmation(action):
        from app.security import request_confirmation
        token = request_confirmation(description, callback)
        log.info(f"[PERM] Confirmação solicitada: {token}")
        return {
            "ok": False,
            "confirm": True,
            "token": token,
            "description": description,
            "risk": risk.value,
        }

    # Executa direto
    try:
        result = callback()
        log.info(f"[PERM] {action} executado: {str(result)[:80]}")
        return {"ok": True, "result": result, "risk": risk.value}
    except Exception as e:
        log.error(f"[PERM] Erro em {action}: {e}")
        return {"ok": False, "error": str(e), "risk": risk.value}
