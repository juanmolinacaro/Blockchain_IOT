"""Leer del repositorio de GitHub aunque sea privado.

Si el repositorio es privado, la escucha necesita un token de GitHub de solo lectura para actualizarse y leer
`data/vigilar.json` y `data/calendario.json`. El token NUNCA va en el repositorio: se guarda en
  * el PC: %USERPROFILE%\\.escucha_github.txt  (lo crea windows/poner_token_github.bat);
  * el servidor: /etc/escucha/github_token     (lo crea nube/poner_token.sh);
  * o la variable GITHUB_TOKEN.
Sin token se usa la dirección pública (sirve mientras el repositorio sea público).
"""
from __future__ import annotations

import os
import urllib.request
from pathlib import Path

REPO = "juanmolinacaro/Blockchain_IOT"
BRANCH = "claude/onchain-replication-strategy-8naui6"
TOKEN_FILES = (Path.home() / ".escucha_github.txt", Path("/etc/escucha/github_token"))


def token() -> str | None:
    t = os.environ.get("GITHUB_TOKEN", "").strip()
    if t:
        return t
    for f in TOKEN_FILES:
        try:
            t = f.read_text(encoding="utf-8").strip()
        except OSError:
            continue
        if t:
            return t
    return None


def _request(url: str, tok: str | None, raw: bool = False) -> urllib.request.Request:
    req = urllib.request.Request(url, headers={"User-Agent": "escucha"})
    if tok:
        req.add_unredirected_header("Authorization", f"Bearer {tok}")   # no se reenvía al redirigir
        if raw:
            req.add_header("Accept", "application/vnd.github.raw")
    return req


def file_request(path: str, tok: str | None = None) -> urllib.request.Request:
    tok = tok if tok is not None else token()
    if tok:
        return _request(f"https://api.github.com/repos/{REPO}/contents/{path}?ref={BRANCH}", tok, raw=True)
    return _request(f"https://raw.githubusercontent.com/{REPO}/{BRANCH}/{path}", None)


def zip_request(tok: str | None = None) -> urllib.request.Request:
    tok = tok if tok is not None else token()
    if tok:
        return _request(f"https://api.github.com/repos/{REPO}/zipball/{BRANCH}", tok)
    return _request(f"https://github.com/{REPO}/archive/refs/heads/{BRANCH}.zip", None)


def read_file(path: str, timeout: float = 15) -> bytes:
    with urllib.request.urlopen(file_request(path), timeout=timeout) as r:
        return r.read()


def read_zip(timeout: float = 60) -> bytes:
    with urllib.request.urlopen(zip_request(), timeout=timeout) as r:
        return r.read()
