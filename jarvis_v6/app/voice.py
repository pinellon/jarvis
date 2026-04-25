"""
app/voice.py — Text-to-Speech com OpenAI TTS (voz humana real)
J.A.R.V.I.S. v4.0
Fallback para pyttsx3 se não tiver chave OpenAI
"""

import os
import io
import threading
import tempfile

_lock = threading.Lock()
_openai_tts_ok = None  # None = não testado ainda

def _try_openai_tts(text: str) -> bool:
    """Tenta usar OpenAI TTS. Retorna True se conseguiu."""
    global _openai_tts_ok
    try:
        from openai import OpenAI
        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY", ""))
        response = client.audio.speech.create(
            model="tts-1",
            voice="onyx",       # onyx = voz masculina profunda (Iron Man vibes)
            input=text[:4096],
            speed=1.0,
        )
        # Salva em temp e reproduz
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as f:
            f.write(response.content)
            tmp_path = f.name

        _play_audio(tmp_path)
        os.unlink(tmp_path)
        _openai_tts_ok = True
        return True
    except Exception as e:
        print(f"[VOICE] OpenAI TTS falhou: {e}")
        _openai_tts_ok = False
        return False

def _play_audio(path: str):
    """Reproduz arquivo de áudio (mp3/wav). Tenta pygame > playsound > os."""
    try:
        import pygame
        pygame.mixer.init()
        pygame.mixer.music.load(path)
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            pygame.time.wait(50)
        return
    except Exception:
        pass

    try:
        import playsound
        playsound.playsound(path, block=True)
        return
    except Exception:
        pass

    # Fallback OS
    import platform, subprocess
    sys_os = platform.system()
    try:
        if sys_os == "Windows":
            import winsound
            winsound.PlaySound(path, winsound.SND_FILENAME)
        elif sys_os == "Darwin":
            subprocess.run(["afplay", path], check=False)
        else:
            subprocess.run(["mpg123", "-q", path], check=False)
    except Exception as e:
        print(f"[VOICE] Não consegui reproduzir áudio: {e}")

def _pyttsx3_speak(text: str):
    """Fallback: pyttsx3 (voz sintética do sistema)."""
    try:
        import pyttsx3
        engine = pyttsx3.init()
        voices = engine.getProperty("voices")
        for v in voices:
            if "brazil" in v.id.lower() or "portuguese" in v.id.lower():
                engine.setProperty("voice", v.id)
                break
        engine.setProperty("rate", 175)
        engine.setProperty("volume", 1.0)
        if len(text) > 300:
            text = text[:300] + "..."
        engine.say(text)
        engine.runAndWait()
    except Exception as e:
        print(f"[VOICE] pyttsx3 falhou: {e}")

def speak(text: str):
    """Fala o texto. Usa OpenAI TTS se disponível, senão pyttsx3."""
    if not text or not text.strip():
        return
    with _lock:
        # Trunca para não demorar muito
        if len(text) > 500:
            text = text[:500] + "..."

        global _openai_tts_ok
        key = os.getenv("OPENAI_API_KEY", "")
        has_key = bool(key and key != "sua_chave_aqui")

        if has_key and _openai_tts_ok is not False:
            if _try_openai_tts(text):
                return

        # Fallback
        _pyttsx3_speak(text)

def speak_async(text: str):
    """Fala em background sem bloquear."""
    threading.Thread(target=speak, args=(text,), daemon=True).start()

# ── v6: delegate to voice_engine ─────────────────────────────
def speak(text: str):
    """Speak using best available backend."""
    try:
        from app.tools.voice_engine import speak as _speak
        _speak(text, block=True)
    except Exception as e:
        import os
        _speak_openai_legacy(text)

def speak_async(text: str):
    try:
        from app.tools.voice_engine import speak_async as _sa
        _sa(text)
    except Exception:
        import threading
        threading.Thread(target=speak, args=(text,), daemon=True).start()
