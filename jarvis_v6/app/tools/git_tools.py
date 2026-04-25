"""
app/tools/git_tools.py — Git com preview e confirmação antes de commit/push
J.A.R.V.I.S. v6.0

Fluxo correto:
  1. status (ver o que mudou)
  2. preview diff
  3. sugerir mensagem de commit
  4. confirmar
  5. commit
  6. push — só com nova confirmação
"""

import subprocess
import os
from pathlib import Path
from app.logger import get_logger

log = get_logger("git")


def _run(args: list, cwd: str = None) -> tuple[int, str, str]:
    try:
        r = subprocess.run(
            ["git"] + args,
            capture_output=True, text=True, timeout=30,
            cwd=cwd or os.getcwd(),
        )
        return r.returncode, r.stdout.strip(), r.stderr.strip()
    except FileNotFoundError:
        return -1, "", "git não encontrado no PATH."
    except subprocess.TimeoutExpired:
        return -1, "", "Timeout (30s)"
    except Exception as e:
        return -1, "", str(e)


def status(repo: str = "") -> dict:
    code, out, err = _run(["status", "--short"], repo or None)
    if code != 0:
        return {"ok": False, "output": err}
    if not out:
        return {"ok": True, "output": "✓ Nada para commitar. Working tree limpa.", "files": []}
    files = [l.strip() for l in out.splitlines() if l.strip()]
    return {"ok": True, "output": out, "files": files}


def diff(repo: str = "", staged: bool = False) -> dict:
    args = ["diff", "--stat"]
    if staged:
        args.insert(1, "--cached")
    code, out, err = _run(args, repo or None)
    return {"ok": code == 0, "output": out or err or "Sem diferenças."}


def suggest_commit_message(repo: str = "") -> str:
    """Usa o diff para sugerir uma mensagem de commit via IA."""
    code, out, err = _run(["diff", "--stat", "HEAD"], repo or None)
    if not out:
        _, out, _ = _run(["status", "--short"], repo or None)
    if not out:
        return "atualizar projeto"
    try:
        import os
        from openai import OpenAI
        from app.config_loader import get
        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY", ""))
        resp = client.chat.completions.create(
            model=get("ai", "model", "gpt-4o-mini"),
            messages=[
                {"role": "system", "content": "Gere UMA mensagem de commit Git em português, clara e concisa (máx 72 chars). Retorne APENAS a mensagem, sem aspas, sem prefixo."},
                {"role": "user", "content": f"Mudanças:\n{out[:800]}"},
            ],
            max_tokens=50,
        )
        return resp.choices[0].message.content.strip().strip('"')
    except Exception:
        return "atualizar projeto"


def add_all(repo: str = "") -> dict:
    code, out, err = _run(["add", "-A"], repo or None)
    return {"ok": code == 0, "output": out or err or "Arquivos adicionados."}


def commit(message: str, repo: str = "") -> dict:
    """Faz commit. Sempre roda git add -A antes."""
    # 1. Verifica se há algo para commitar
    st = status(repo)
    if not st["files"]:
        return {"ok": False, "output": "Nada para commitar."}

    # 2. Sugere mensagem se não foi dada
    if not message or message.strip() == "":
        message = suggest_commit_message(repo)

    # 3. add + commit
    add_all(repo)
    code, out, err = _run(["commit", "-m", message], repo or None)
    if code == 0:
        log.info(f"[GIT] commit: {message}")
        return {"ok": True, "output": f"✓ Commit: \"{message}\"", "message": message}
    return {"ok": False, "output": err}


def push(repo: str = "") -> dict:
    code, out, err = _run(["push"], repo or None)
    if code == 0:
        log.info("[GIT] push bem-sucedido")
        return {"ok": True, "output": out or "✓ Push enviado."}
    return {"ok": False, "output": err}


def pull(repo: str = "") -> dict:
    code, out, err = _run(["pull"], repo or None)
    return {"ok": code == 0, "output": out or err}


def branch(name: str = "", repo: str = "") -> dict:
    if name:
        code, out, err = _run(["checkout", "-b", name], repo or None)
        return {"ok": code == 0, "output": out or err or f"Branch '{name}' criada."}
    code, out, err = _run(["branch", "-a"], repo or None)
    return {"ok": code == 0, "output": out or err}


def log_commits(n: int = 5, repo: str = "") -> dict:
    code, out, err = _run(
        ["log", f"-{n}", "--oneline", "--decorate", "--graph"],
        repo or None
    )
    return {"ok": code == 0, "output": out or err or "Sem histórico."}


def dispatch(action: str, params: dict) -> str:
    repo = params.get("repo", "")
    msg  = params.get("message", params.get("args", ""))
    name = params.get("name", "")

    handlers = {
        "status": lambda: status(repo)["output"],
        "diff":   lambda: diff(repo)["output"],
        "commit": lambda: commit(msg, repo)["output"],
        "push":   lambda: push(repo)["output"],
        "pull":   lambda: pull(repo)["output"],
        "branch": lambda: branch(name, repo)["output"],
        "log":    lambda: log_commits(5, repo)["output"],
    }
    fn = handlers.get(action)
    if fn:
        return fn()
    return f"Ação git desconhecida: {action}"
