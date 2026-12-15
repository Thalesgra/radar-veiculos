"""OLX: lê a lista de anúncios embutida na página (__NEXT_DATA__). Pega muito particular."""
import json
import re
import time

from .http import baixar, data_iso, int_ou_none, preco_num

_NEXT = re.compile(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', re.S)


def _props(ad):
    out = {}
    for p in ad.get("properties") or []:
        out[p.get("name")] = p.get("value")
    return out


def _cidade(ad):
    det = ad.get("locationDetails") or {}
    if det.get("municipality"):
        return det["municipality"], det.get("uf") or "SP"
    loc = ad.get("location") or ""
    # formatos comuns: "Bebedouro - SP", "Bebedouro, Centro"
    m = re.match(r"\s*([^,\-]+?)\s*(?:[-,]\s*([A-Z]{2}))?\s*(?:,|$)", loc)
    if m:
        return m.group(1).strip(), (m.group(2) or "SP")
    return loc, "SP"


def _converter(ad, tipo):
    p = _props(ad)
    cidade, uf = _cidade(ad)
    imagens = ad.get("images") or []
    foto = None
    if imagens:
        foto = imagens[0].get("original") or imagens[0].get("originalWebp") or imagens[0].get("thumbnail")
    ano = int_ou_none(p.get("regdate"))
    return {
        "id": f"olx-{ad.get('listId') or ad.get('id')}",
        "fonte": "OLX",
        "tipo": tipo,
        "titulo": ad.get("subject") or ad.get("title") or "",
        "marca": p.get("vehicle_brand") or "",
        "modelo": p.get("vehicle_model") or "",
        "versao": p.get("vehicle_version") or "",
        "ano": ano,
        "km": int_ou_none(p.get("mileage")),
        "cor": p.get("carcolor") or p.get("color") or "",
        "cambio": p.get("gearbox") or "",
        "combustivel": p.get("fuel") or "",
        "preco": preco_num(ad.get("price") or ad.get("priceValue")),
        "cidade": cidade,
        "uf": uf,
        "vendedor": "Loja" if ad.get("professionalAd") else "Particular",
        "loja": (ad.get("sellerName") or (ad.get("user") or {}).get("name") or "") if ad.get("professionalAd") else "",
        "url": ad.get("url") or ad.get("friendlyUrl") or "",
        "foto": foto,
        "publicado_em": data_iso(ad.get("origListTime") or ad.get("date")),
    }


def buscar(cfg):
    resultados = []
    for item in cfg.get("urls", []):
        url_base, tipo = item["url"], item.get("tipo", "Carro")
        for pagina in range(1, cfg.get("paginas", 3) + 1):
            sep = "&" if "?" in url_base else "?"
            url = url_base + (f"{sep}o={pagina}" if pagina > 1 else "")
            html = baixar(url, {"Referer": "https://www.olx.com.br/"})
            m = _NEXT.search(html)
            if not m:
                raise RuntimeError("OLX mudou a página ou bloqueou o acesso (sem __NEXT_DATA__)")
            dados = json.loads(m.group(1))
            ads = (dados.get("props", {}).get("pageProps", {}) or {}).get("ads") or []
            ads = [a for a in ads if a.get("listId") or a.get("subject")]
            if not ads:
                break
            resultados += [_converter(a, tipo) for a in ads]
            time.sleep(2)
    return resultados
