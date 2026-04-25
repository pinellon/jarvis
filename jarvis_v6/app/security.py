"""
app/security.py — Sistema de segurança com confirmações para ações destrutivas
J.A.R.V.I.S. v5.0
"""

import threading
from app.config_loader import get
from app.logger import get_logger

log = get_logger("security")

# Ações pendentes de confirmação: {token: {action, callback, expires}}
_pending: dict = {}
_lock = threading.Lock()


def _is_sensitive(text: str) -> bool:
    t = text.lower()
    sensitive = get("security", "sensitive_commands", [
        "formatar", "deletar tudo", "rm -rf", "drop table"
    ])
    return any(s in t for s in sensitive)


def needs_confirmation(intent: str, text: str) -> bool:
    cfg = get("security", {})
    if intent == "kill_process" and cfg.get("confirm_destructive", True):
        return True
    if intent == "git" and "push" in text.lower() and cfg.get("confirm_git_push", False):
        return True
    if intent == "profile" and cfg.get("confirm_profile_switch", False):
        return True
    if _is_sensitive(text):
        return True
    return False


def request_confirmation(action_label: str, callback, timeout: int = 30) -> str:
    """Cria uma confirmação pendente e retorna o token."""
    import time, uuid
    token = str(uuid.uuid4())[:8]
    with _lock:
        _pending[token] = {
            "label": action_label,
            "callback": callback,
            "expires": time.time() + timeout,
        }

    # Auto-expire
    def _expire():
        import time as t
        t.sleep(timeout)
        with _lock:
            _pending.pop(token, None)

    threading.Thread(target=_expire, daemon=True).start()

    from app.bridge import push_event
    push_event("confirm_request", {"token": token, "label": action_label, "timeout": timeout})
    log.info(f"Confirmação solicitada: [{token}] {action_label}")
    return token


def confirm(token: str) -> str:
    """Confirma e executa a ação pendente."""
    import time
    with _lock:
        item = _pending.pop(token, None)
    if not item:
        return "Token inválido ou expirado."
    if time.time() > item["expires"]:
        return "Confirmação expirou."
    try:
        result = item["callback"]()
        log.info(f"Ação confirmada: [{token}] {item['label']}")
        return result or "Executado."
    except Exception as e:
        log.error(f"Erro ao executar ação confirmada: {e}")
        return f"Erro: {e}"


def cancel(token: str) -> str:
    with _lock:
        item = _pending.pop(token, None)
    if item:
        log.info(f"Ação cancelada: [{token}] {item['label']}")
        return "Cancelado."
    return "Token não encontrado."


def list_pending() -> list:
    import time
    with _lock:
        return [
            {"token": k, "label": v["label"]}
            for k, v in _pending.items()
            if time.time() < v["expires"]
        ]
