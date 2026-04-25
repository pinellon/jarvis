"""
app/listener.py — Escuta contínua 24h com transcrição em tempo real
J.A.R.V.I.S. v4.0
"""

import time
import threading
import speech_recognition as sr
from app.bridge import add_log, push_event

WAKE_WORDS = ["jarvis", "j.a.r.v.i.s", "jarvs", "jarvi", "járvis"]

# Callback para transcrição em tempo real
_realtime_callback = None

# Estado global para polling da UI
_voice_state = {
    "listening": False,
    "last_text": "",
    "last_response": "",
}

def get_status() -> dict:
    """Retorna estado atual do listener para a UI."""
    return dict(_voice_state)

def set_realtime_callback(fn):
    global _realtime_callback
    _realtime_callback = fn

class ContinuousListener:
    def __init__(self):
        self.recognizer = sr.Recognizer()
        self.recognizer.dynamic_energy_threshold = True
        self.recognizer.energy_threshold = 300
        self.recognizer.pause_threshold = 0.8
        self._active = True
        self._conversation_mode = False
        self._conv_timeout = 0
        self._current_transcript = ""

    def run_forever(self):
        add_log("listener", "🎙️ Escuta contínua iniciada. Diga 'Jarvis'.")
        while self._active:
            try:
                with sr.Microphone() as source:
                    self.recognizer.adjust_for_ambient_noise(source, duration=0.5)
                    while self._active:
                        try:
                            audio = self.recognizer.listen(source, timeout=5, phrase_time_limit=10)
                            threading.Thread(
                                target=self._process_audio, args=(audio,), daemon=True
                            ).start()
                        except sr.WaitTimeoutError:
                            if self._conversation_mode and time.time() > self._conv_timeout:
                                self._conversation_mode = False
                                add_log("listener", "💤 Modo conversa encerrado.")
                                push_event("conv_mode", False)
                            continue
                        except Exception as e:
                            add_log("listener", f"⚠️ Erro captura: {e}")
                            time.sleep(1)
                            break
            except Exception as e:
                add_log("listener", f"⚠️ Microfone indisponível: {e}. Tentando em 10s...")
                time.sleep(10)

    def _process_audio(self, audio):
        try:
            text = self.recognizer.recognize_google(audio, language="pt-BR").lower()
            add_log("listener", f"🗣️ Ouvi: '{text}'")
            push_event("transcript", text)

            has_wake = any(w in text for w in WAKE_WORDS)
            in_conv = self._conversation_mode and time.time() < self._conv_timeout

            if has_wake or in_conv:
                command = text
                for w in WAKE_WORDS:
                    command = command.replace(w, "").strip(", .")

                if any(x in command for x in ["silêncio", "para", "parar", "calar", "chega"]):
                    self._conversation_mode = False
                    _voice_state["listening"] = False
                    add_log("listener", "🔇 Modo conversa encerrado.")
                    from app.voice import speak_async
                    speak_async("Entendido.")
                    push_event("conv_mode", False)
                    return

                if command:
                    self._conversation_mode = True
                    self._conv_timeout = time.time() + 30
                    _voice_state["listening"] = True
                    _voice_state["last_text"] = command
                    push_event("conv_mode", True)
                    add_log("listener", f"🎯 Comando: '{command}'")
                    self._execute_command(command)
        except sr.UnknownValueError:
            pass
        except sr.RequestError as e:
            add_log("listener", f"⚠️ STT offline: {e}")

    def _execute_command(self, text: str):
        try:
            from app.agent import classify_intent, dispatch
            from app.voice import speak_async

            intent = classify_intent(text)
            response = dispatch(intent, text)

            if not response:
                # Fallback: GPT chat puro
                from app.assistant import process_message
                response = process_message(text)

            if response:
                add_log("jarvis", response[:150])
                _voice_state["last_response"] = response
                speak_async(response)
                push_event("voice_response", {"user": text, "jarvis": response})
        except Exception as e:
            add_log("listener", f"❌ Erro: {e}")

    def stop(self):
        self._active = False
        _voice_state["listening"] = False
