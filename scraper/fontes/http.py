import re
import gzip
import json
import time
import urllib.request

NAVEGADOR = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
)


def baixar(url: str, headers: dict | None = None, tentativas: int = 2) -> str:
    h = {
        "User-Agent": NAVEGADOR,
        "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
        "Accept-Language": "pt-BR,pt;q=0.9",
        "Accept-Encoding": "gzip",
    }
    h.update(headers or {})
    erro = None
    for i in range(tentativas):
        try:
            req = urllib.request.Request(url, headers=h)
            with urllib.request.urlopen(req, timeout=60) as r:
                corpo = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    corpo = gzip.decompress(corpo)
                return corpo.decode("utf-8", "replace")
        except Exception as e:  # noqa: BLE001
            erro = e
            time.sleep(3 * (i + 1))
    raise erro


def baixar_json(url: str, headers: dict | None = None):
    return json.loads(baixar(url, headers))


def preco_num(valor) -> float | None:
    if valor is None:
        return None
    if isinstance(valor, (int, float)):
        return float(valor) or None
    s = "".join(ch for ch in str(valor) if ch.isdigit() or ch == ",")
    s = s.split(",")[0]
    return float(s) if s else None


def int_ou_none(valor):
    try:
        if isinstance(valor, (int, float)):
            return int(valor)
        s = str(valor).split(",")[0]
        if re.fullmatch(r"\s*\d+\.\d{1,2}\s*", s):  # "2022.0"
            s = s.split(".")[0]
        s = "".join(ch for ch in s if ch.isdigit())
        return int(s) if s else None
    except Exception:  # noqa: BLE001
        return None


def data_iso(valor):
    """Converte timestamp (s/ms) ou texto ISO em data ISO com fuso de Brasília. None se não der."""
    from datetime import datetime, timedelta, timezone
    brt = timezone(timedelta(hours=-3))
    if valor in (None, "", 0):
        return None
    try:
        if isinstance(valor, (int, float)) or str(valor).isdigit():
            v = float(valor)
            if v > 1e12:
                v /= 1000
            return datetime.fromtimestamp(v, brt).isoformat(timespec="seconds")
        txt = str(valor).replace("Z", "+00:00")
        d = datetime.fromisoformat(txt[:25] if "+" in txt[19:] or "-" in txt[19:] else txt[:19])
        if d.tzinfo is None:
            d = d.replace(tzinfo=brt)
        return d.astimezone(brt).isoformat(timespec="seconds")
    except Exception:  # noqa: BLE001
        return None


def primeira_data(d: dict, *chaves):
    for k in chaves:
        if isinstance(d, dict) and d.get(k):
            r = data_iso(d[k])
            if r:
                return r
    return None
