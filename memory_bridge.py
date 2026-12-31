"""In-process policy gate for the optional, offline Mem0 sidecar.

The caller owns the records and scope. Only one authorized projection is visible
to each ephemeral index. No user identifier, database or API key goes to Mem0.
"""
import atexit
import json
import os
from pathlib import Path
import queue
import re
import subprocess
import threading

ROOT = Path(__file__).resolve().parent
import install_layout
PY = install_layout.MEMORY / ("python.exe" if install_layout.RELEASE else
                              "Scripts/python.exe" if os.name == "nt" else "bin/python")
WORKER = ROOT / "mem0_worker.py"
_guard = threading.Lock()
_child = None
_secret = re.compile(r"(?i)(?:\b(?:api[ _-]?key|password|secret|token|cookie|authorization|sessionid)\s*[:=：]\s*\S+|(?:密码|令牌|密钥|验证码)\s*(?:是|为|[:：=])\s*\S+|bearer\s+\S+|(?:sk-|ghp_|github_pat_|AKIA)[a-z0-9_-]{10,}|-----BEGIN .*PRIVATE KEY)")


def safe(text):
    return isinstance(text, str) and bool(text.strip()) and not _secret.search(text)


def _close():
    global _child
    child, _child = _child, None
    if child:
        if child.poll() is None:
            child.kill()
        child.wait(timeout=3)
        child.stdin.close()
        child.stdout.close()


atexit.register(_close)


def _exchange(request):
    global _child
    if _child is None or _child.poll() is not None:
        _close()
        env = {k: v for k, v in os.environ.items() if k.upper() in {
            "SYSTEMROOT", "WINDIR", "USERPROFILE", "TEMP", "TMP", "LOCALAPPDATA",
            "PROGRAMFILES", "APPDATA", "PATH", "NUMBER_OF_PROCESSORS"}}
        if install_layout.RELEASE:env["QIANXUN_DESKTOP"]="1"
        _child = subprocess.Popen([str(PY), "-I", "-B", "-X", "utf8", str(WORKER)],
                                  cwd=ROOT, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    replies = queue.Queue(maxsize=1)

    def transfer(child):
        try:
            child.stdin.write(json.dumps(request, ensure_ascii=False).encode() + b"\n")
            child.stdin.flush()
            replies.put(json.loads(child.stdout.readline()))
        except Exception:
            replies.put({})

    threading.Thread(target=transfer, args=(_child,), daemon=True).start()
    result = replies.get(timeout=18)
    return result["indices"]


def recall(query, rows, limit=5):
    if not safe(query) or not isinstance(rows, list) or len(rows) > 4000:
        return None
    candidates = {}
    for index, text in enumerate(rows):
        if safe(text):
            candidates.setdefault(text.strip()[:1200], index)
    if not candidates:
        return []
    if not PY.is_file() or not _guard.acquire(timeout=5):
        return None
    try:
        mapping = list(candidates.values())
        ranked = _exchange(dict(query=query[:600], rows=list(candidates), limit=min(limit, len(mapping))))
        if not ranked:
            return None
        return [(mapping[i], score) for i, score in ranked if 0 <= i < len(mapping) and score >= .4]
    except Exception:
        _close()
        return None
    finally:
        _guard.release()


def command(body):
    rows = body.get("rows")
    if not isinstance(rows, list) or not all(isinstance(x, str) for x in rows):
        return {"error": "记忆格式无效"}
    matches = recall(body.get("query"), rows)
    if matches is None:
        return {"error": "本机 Mem0 不可用，已回退到本机文字匹配"}
    return {"engine": "Mem0 · 本地 BGE", "matches": matches}
