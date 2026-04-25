"""
app/tools/voice_engine.py — Engine de voz melhorada
J.A.R.V.I.S. v6.0

Prioridade TTS:
  1. OpenAI TTS (melhor qualidade)
  2. pyttsx3 local
  3. Sinaliza JS para usar Web Speech API (navegador)

Prioridade STT:
  1. Faster-Whisper local (se instalado)
  2. Google Speech (via SpeechRecognition, online)
  3. Vosk (offline, se instalado)
"""

import os
import io
import threading
import tempfile
from pathlib import Path
from app.logger import get_logger
from app.config_loader import get

log = get_logger("voice_engine")

_tts_lock = threading.Lock()
_tts_backend = None   # cache do backend escolhido


# ─────────────────────────────────────────────────────────────────────────────
#  TTS
# ─────────────────────────────────────────────────────────────────────────────

def detect_tts_backend() -> str:
    """Detecta o melhor backend TTS disponível."""
    global _tts_backend
    if _tts_backend:
        return _tts_backend

    # 1. OpenAI TTS
    if os.getenv("OPENAI_API_KEY", "") not in ("", "sua_chave_aqui"):
        _tts_backend = "openai"
        log.info("TTS backend: OpenAI")
        return _tts_backend

    # 2. pyttsx3
    try:
        import pyttsx3
        _tts_backend = "pyttsx3"
        log.info("TTS backend: pyttsx3")
        return _tts_backend
    except ImportError:
        pass

    # 3. Sinaliza JS
    _tts_backend = "browser"
    log.info("TTS backend: browser (Web Speech API)")
    return _tts_backend


def speak(text: str, block: bool = False) -> bool:
    """Fala o texto usando o melhor backend disponível."""
    if not text or not text.strip():
        return False

    # Limita tamanho para não explodir
    max_chars = get("voice", "tts_max_chars", 500)
    text = text[:max_chars]

    backend = detect_tts_backend()

    if backend == "openai":
        if block:
            return _speak_openai(text)
        t = threading.Thread(target=_speak_openai, args=(text,), daemon=True)
        t.start()
        return True

    if backend == "pyttsx3":
        if block:
            return _speak_pyttsx3(text)
        t = threading.Thread(target=_speak_pyttsx3, args=(text,), daemon=True)
        t.start()
        return True

    # browser: emite evento para o JS usar Web Speech API
    from app.bridge import push_event
    push_event("tts_browser", {"text": text})
    return True


def speak_async(text: str):
    """Atalho para fala não-bloqueante."""
    speak(text, block=False)


def _speak_openai(text: str) -> bool:
    try:
        from openai import OpenAI
        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY", ""))
        voice = get("ai", "tts_voice", "onyx")
        model = get("ai", "model_tts", "tts-1")

        with _tts_lock:
            resp = client.audio.speech.create(
                model=model, voice=voice, input=text, response_format="mp3"
            )
            audio_data = resp.read()

        # Toca via pygame ou playsound
        try:
            import pygame
            pygame.mixer.init()
            sound = pygame.mixer.Sound(io.BytesIO(audio_data))
            sound.play()
            while pygame.mixer.get_busy():
                import time; time.sleep(0.05)
            return True
        except ImportError:
            pass

        # Fallback: salva mp3 e toca
        with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False, prefix="jarvis_tts_") as f:
            f.write(audio_data)
            tmp = f.name
        _play_file(tmp)
        return True

    except Exception as e:
        log.error(f"OpenAI TTS falhou: {e}")
        return _speak_pyttsx3(text)   # fallback


def _speak_pyttsx3(text: str) -> bool:
    try:
        import pyttsx3
        engine = pyttsx3.init()
        voices = engine.getProperty("voices")
        # Tenta voz em português
        for v in voices:
            if "pt" in v.id.lower() or "brazil" in v.id.lower() or "portuguese" in v.id.lower():
                engine.setProperty("voice", v.id)
                break
        engine.setProperty("rate", 170)
        engine.setProperty("volume", 0.95)
        engine.say(text)
        engine.runAndWait()
        return True
    except Exception as e:
        log.error(f"pyttsx3 falhou: {e}")
        return False


def _play_file(path: str):
    """Toca arquivo de áudio multiplataforma."""
    import platform, subprocess
    sys = platform.system()
    try:
        if sys == "Windows":
            import os; os.startfile(path)
        elif sys == "Darwin":
            subprocess.run(["afplay", path], check=False)
        else:
            for player in ["mpg123", "ffplay", "aplay", "paplay"]:
                try:
                    subprocess.run([player, path], check=False, capture_output=True)
                    break
                except FileNotFoundError:
                    continue
    except Exception as e:
        log.error(f"_play_file falhou: {e}")


# ─────────────────────────────────────────────────────────────────────────────
#  STT
# ─────────────────────────────────────────────────────────────────────────────

def detect_stt_backend() -> str:
    """Detecta o melhor backend STT disponível."""
    try:
        import faster_whisper
        log.info("STT backend: faster-whisper (local)")
        return "faster_whisper"
    except ImportError:
        pass
    try:
        import vosk
        model_path = Path(__file__).parent.parent.parent / "models" / "vosk-model-small-pt"
        if model_path.exists():
            log.info("STT backend: Vosk (offline)")
            return "vosk"
    except ImportError:
        pass
    log.info("STT backend: Google Speech (online)")
    return "google"


def transcribe_audio_file(path: str, language: str = "pt-BR") -> str:
    """Transcreve um arquivo de áudio."""
    backend = detect_stt_backend()

    if backend == "faster_whisper":
        return _transcribe_faster_whisper(path, language)
    if backend == "vosk":
        return _transcribe_vosk(path)
    return _transcribe_google(path, language)


def _transcribe_faster_whisper(path: str, language: str) -> str:
    try:
        from faster_whisper import WhisperModel
        model = WhisperModel("small", device="cpu", compute_type="int8")
        lang = language.split("-")[0]  # "pt-BR" → "pt"
        segments, _ = model.transcribe(path, language=lang)
        return " ".join([s.text for s in segments]).strip()
    except Exception as e:
        log.error(f"faster-whisper: {e}")
        return ""


def _transcribe_vosk(path: str) -> str:
    try:
        import wave, json
        from vosk import Model, KaldiRecognizer
        model_path = str(Path(__file__).parent.parent.parent / "models" / "vosk-model-small-pt")
        model = Model(model_path)
        wf = wave.open(path, "rb")
        rec = KaldiRecognizer(model, wf.getframerate())
        results = []
        while True:
            data = wf.readframes(4000)
            if not data: break
            if rec.AcceptWaveform(data):
                results.append(json.loads(rec.Result()).get("text", ""))
        results.append(json.loads(rec.FinalResult()).get("text", ""))
        return " ".join(results).strip()
    except Exception as e:
        log.error(f"Vosk: {e}")
        return ""


def _transcribe_google(path: str, language: str) -> str:
    try:
        import speech_recognition as sr
        r = sr.Recognizer()
        with sr.AudioFile(path) as source:
            audio = r.record(source)
        return r.recognize_google(audio, language=language)
    except Exception as e:
        log.error(f"Google STT: {e}")
        return ""


# ─────────────────────────────────────────────────────────────────────────────
#  Info
# ─────────────────────────────────────────────────────────────────────────────

def get_voice_status() -> dict:
    return {
        "tts_backend": detect_tts_backend(),
        "stt_backend": detect_stt_backend(),
    }
