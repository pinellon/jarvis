"""
app/messaging.py — Integração WhatsApp / Telegram
J.A.R.V.I.S. v5.0

TELEGRAM: Funcional via python-telegram-bot.
WHATSAPP: Stub que abre Web WhatsApp (integração completa requer Node.js + whatsapp-web.js).
"""

import threading
import os
from app.config_loader import get
from app.logger import get_logger

log = get_logger("messaging")

# ─────────────────────────────────────────────────────────────────────────────
# TELEGRAM
# ─────────────────────────────────────────────────────────────────────────────

_tg_bot = None
_tg_thread = None


def start_telegram():
    """Inicia bot do Telegram se configurado."""
    cfg = get("messaging", {}).get("telegram", {})
    if not cfg.get("enabled", False):
        return
    token = cfg.get("token", "") or os.getenv("TELEGRAM_BOT_TOKEN", "")
    if not token:
        log.warning("Telegram habilitado mas sem token. Configure messaging.telegram.token no config.yaml ou TELEGRAM_BOT_TOKEN no .env")
        return

    def _run():
        try:
            from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters

            allowed = cfg.get("allowed_users", [])
            app_cfg = get("ai", {})

            async def _start(update, context):
                await update.message.reply_text("JARVIS online. Como posso ajudar?")

            async def _handle(update, context):
                uid = update.effective_user.id
                if allowed and uid not in allowed:
                    await update.message.reply_text("Acesso não autorizado.")
                    return
                text = update.message.text or ""
                log.info(f"Telegram [{uid}]: {text[:80]}")
                from app.assistant import process_message
                response = process_message(text)
                await update.message.reply_text(response)

            application = ApplicationBuilder().token(token).build()
            application.add_handler(CommandHandler("start", _start))
            application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, _handle))
            log.info("🤖 Bot Telegram iniciado.")
            from app.bridge import add_log
            add_log("telegram", "🤖 Bot Telegram online.")
            application.run_polling()
        except ImportError:
            log.error("python-telegram-bot não instalado. Execute: pip install python-telegram-bot")
        except Exception as e:
            log.error(f"Erro Telegram: {e}")

    _tg_thread = threading.Thread(target=_run, daemon=True, name="TelegramBot")
    _tg_thread.start()


# ─────────────────────────────────────────────────────────────────────────────
# WHATSAPP (Web stub)
# ─────────────────────────────────────────────────────────────────────────────

def send_whatsapp_message(phone: str, message: str) -> str:
    """
    Abre WhatsApp Web com mensagem pré-preenchida.
    Para automação completa via API, é necessário Node.js + whatsapp-web.js.
    """
    import webbrowser, urllib.parse
    msg_enc = urllib.parse.quote(message)
    phone_clean = phone.replace("+", "").replace(" ", "").replace("-", "")
    url = f"https://wa.me/{phone_clean}?text={msg_enc}"
    webbrowser.open(url)
    log.info(f"WhatsApp aberto para {phone}")
    return f"WhatsApp aberto para {phone}."


def start_messaging():
    """Inicializa todos os sistemas de mensageria configurados."""
    start_telegram()

    # WhatsApp não precisa de thread permanente (Web stub)
    wacfg = get("messaging", {}).get("whatsapp", {})
    if wacfg.get("enabled", False):
        log.info("WhatsApp: modo Web stub ativo (não requer servidor).")
        from app.bridge import add_log
        add_log("whatsapp", "📱 WhatsApp Web stub ativo.")
