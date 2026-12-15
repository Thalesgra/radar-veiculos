"""Mobiauto: estoque de praticamente todas as lojas da região, cidade por cidade, com nome da loja e localização exata."""
import json
import re
import time
import unicodedata

from .http import baixar

_NEXT = re.compile(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', re.S)
FOTO = "https://image1.mobiauto.com.br/images/api/images/v1.0/{}/transform/fl_progressive,f_webp,q_80,w_480"
TIPOS = {"carros": "Carro", "motos": "Moto"}


def _slug(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-") or "x"


def _nome(x):
    return (x or {}).get("name") or ""


def _converter(r, cidade_slug, pasta):
    trim = r.get("trim") or {}
    modelo = trim.get("model") or {}
    loja = r.get("dealer") or {}
    loc = loja.get("location") or {}
    marca, nome_modelo, versao = _nome(trim.get("make")), modelo.get("name") or "", trim.get("name") or ""
    ano = modelo.get("year") or trim.get("productionYear")
    coords = None
    try:
        lat, lon = (float(v) for v in str(loc.get("coordinates") or "").split(","))
        coords = [lat, lon]
    except Exception:  # noqa: BLE001
        pass
    imgs = sorted(r.get("images") or [], key=lambda i: i.get("position", 0))
    url = (f"https://www.mobiauto.com.br/comprar/{pasta}/{cidade_slug}/{_slug(marca)}/{_slug(nome_modelo)}/"
           f"{ano}/{_slug(versao)}/detalhes/{r.get('id')}")
    return {
        "id": f"mob-{r.get('id')}",
        "fonte": "Mobiauto",
        "tipo": TIPOS.get(pasta, "Carro"),
        "titulo": f"{marca} {nome_modelo} {versao}".strip(),
        "marca": marca,
        "modelo": nome_modelo,
        "versao": versao,
        "ano": ano,
        "km": r.get("km"),
        "cor": "",
        "cambio": _nome(trim.get("transmission")),
        "combustivel": _nome(trim.get("fuel")),
        "preco": float(r["price"]) if r.get("price") else None,
        "cidade": loc.get("city") or "",
        "uf": loc.get("state") or "SP",
        "coords": coords,
        "vendedor": "Loja",
        "loja": (loja.get("name") or "").title(),
        "url": url,
        "foto": FOTO.format(imgs[0]["imageId"]) if imgs else None,
        "publicado_em": None,
    }


def buscar(cfg):
    saida, vistos = [], set()
    for pasta in cfg.get("tipos", ["carros", "motos"]):
        for cidade in cfg.get("cidades", []):
            slug, max_pag = cidade["slug"], cidade.get("max_paginas", cfg.get("max_paginas", 15))
            inicio, total = len(saida), 0
            for pagina in range(1, max_pag + 1):
                url = f"https://www.mobiauto.com.br/comprar/{pasta}/{slug}" + (f"?page={pagina}" if pagina > 1 else "")
                try:
                    html = baixar(url, {"Referer": "https://www.mobiauto.com.br/"}, tentativas=1)
                except Exception as e:  # noqa: BLE001  (cidade sem anúncios ou fora do ar: segue para a próxima)
                    print(f"  [mobiauto] {pasta}/{slug} p{pagina}: {e}")
                    break
                m = _NEXT.search(html)
                if not m:
                    break
                deals = (json.loads(m.group(1)).get("props", {}).get("pageProps", {}) or {}).get("deals") or {}
                total = deals.get("numResults") or total
                novos = [r for r in deals.get("results") or [] if r.get("id") not in vistos]
                if not novos:
                    break
                for r in novos:
                    vistos.add(r.get("id"))
                    saida.append(_converter(r, slug, pasta))
                if pagina * 24 >= (deals.get("numResults") or 0):
                    break
                time.sleep(1.2)
            # cidade grande lida só em parte: os carros entram e saem da lista conforme a ordem do site,
            # então não dá para dizer quais são novos de verdade -> nunca marcamos como "novo" (evita relatório falso)
            parcial = total > (len(saida) - inicio) + 5
            for a in saida[inicio:]:
                a["base"] = f"mob:{pasta}:{slug}"
                a["parcial"] = parcial
    return saida
