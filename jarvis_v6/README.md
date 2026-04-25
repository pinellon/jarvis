# J.A.R.V.I.S. v5.0 — Quantum Core

Assistente IA desktop pessoal do Nicolas Pinello.

## 🚀 Como rodar

### Windows
```
run.bat
```

### Linux / macOS
```
chmod +x run.sh && ./run.sh
```

### Manual
```bash
pip install -r requirements.txt
python main.py
```

## ⚙️ Configuração

Edite `.env`:
```
OPENAI_API_KEY=sk-...
TELEGRAM_BOT_TOKEN=  (opcional)
```

Edite `config.yaml` para personalizar tudo:
- Modelos de IA, voz, limites
- Wake words
- Thresholds de alerta
- Rotinas agendadas
- Modo gamer (jogos detectados)
- Integração Telegram/WhatsApp
- Logging

## 🆕 Novidades v5.0

| Feature | Status |
|---|---|
| **Agent com classificação de intenção** | ✅ |
| **Configuração central (config.yaml)** | ✅ |
| **Sistema de segurança com confirmações** | ✅ |
| **Agenda inteligente + rotinas automáticas** | ✅ |
| **Lembretes rápidos com timer** | ✅ |
| **Modo gamer automático (detecta jogos)** | ✅ |
| **Sistema de logs profissional (arquivo rotativo)** | ✅ |
| **Integração Telegram (Bot funcional)** | ✅ |
| **Integração WhatsApp Web (stub)** | ✅ |
| Memória persistente SQLite | ✅ |
| OpenAI TTS (voz humana) | ✅ |
| Screenshot + análise GPT-4o Vision | ✅ |
| Núcleo 3D Three.js | ✅ |
| Git por voz/texto | ✅ |
| Perfis de ambiente | ✅ |
| Monitor CPU/RAM com alertas | ✅ |
| Executor de código inline | ✅ |
| Notas com exportação .md | ✅ |
| Clipboard inteligente | ✅ |
| Auto-repair de dependências | ✅ |

## ❌ O que não foi implementado

| Feature | Motivo |
|---|---|
| **Memória com embeddings (vetorial)** | Requer ChromaDB/Qdrant + modelo embedding — muito pesado, adicionado na lista de próximos passos |
| **Wake word offline** | Requer Porcupine/Picovoice (licença paga) ou Vosk (setup complexo) — o sistema usa `recognize_google` |
| **Reconhecimento de voz 100% offline** | Idem — Whisper local seria possível mas precisa de GPU |
| **Auto-update do sistema (GitHub)** | Estrutura pronta no config.yaml, mas requer repositório público configurado |
| **Arquitetura de plugins (hot-reload)** | Base modular existe mas carregamento dinâmico de plugins externos não implementado |

## 💬 Comandos de voz
Diga **"Jarvis"** + comando qualquer — o Agent v5.0 classifica a intenção automaticamente.

## 📁 Estrutura

```
jarvis_v5/
├── main.py
├── config.yaml          ← Configuração central
├── requirements.txt
├── .env
├── logs/                ← Logs rotativos
├── data/
│   └── jarvis_memory.db
└── app/
    ├── agent.py         ← Intent engine v5.0
    ├── assistant.py     ← IA + memória
    ├── automation.py    ← Controle de apps
    ├── bridge.py        ← API Python↔JavaScript
    ├── config_loader.py ← config.yaml
    ├── gamer.py         ← Modo gamer automático
    ├── listener.py      ← Escuta de voz
    ├── logger.py        ← Logs profissional
    ├── memory.py        ← SQLite
    ├── messaging.py     ← Telegram + WhatsApp
    ├── scheduler.py     ← Agenda + lembretes
    ├── security.py      ← Confirmações
    └── voice.py         ← TTS
```
