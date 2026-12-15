"""Mercado Livre: API oficial. Descobre sozinho os códigos de SP e das cidades da região.

Se o Mercado Livre exigir login na API, crie um app grátis em developers.mercadolivre.com.br
e salve o token no segredo ML_ACCESS_TOKEN do GitHub (o robô usa se existir).
"""
import os
import time
import urllib.parse

from ..cidades import normalizar, CIDADES
from .http import baixar_json, int_ou_none, primeira_data

API = "https://api.mercadolibre.com/sites/MLB/search"
CATEGORIAS = {"Carro": "MLB1744", "Moto": "MLB1763", "Caminhão": "MLB1748"}
_REGIAO = {normalizar(c) for c in CIDADES}


def _headers():
    tok = os.environ.get("ML_ACCESS_TOKEN")
    return {"Authorization": f"Bearer {tok}", "Accept": "application/json"} if tok else {"Accept": "application/json"}


def _get(params):
    return baixar_json(API + "?" + urllib.parse.urlencode(params), _headers())


def _filtro(dados, fid):
    for f in dados.get("available_filters", []):
        if f.get("id") == fid:
            return f.get("values", [])
    return []


def _attr(item, *ids):
    for a in item.get("attributes") or []:
        if a.get("id") in ids:
            return a.get("value_name") or ""
    return ""


def _cidade(item):
    loc = item.get("location") or {}
    if loc.get("city"):
        return loc["city"].get("name", ""), "SP"
    end = item.get("address") or item.get("seller_address") or {}
    cidade = end.get("city_name") or (end.get("city") or {}).get("name", "")
    return cidade, "SP"


def _converter(item, tipo):
    cidade, uf = _cidade(item)
    foto = (item.get("thumbnail") or "").replace("-I.jpg", "-O.jpg").replace("http://", "https://")
    return {
        "id": f"ml-{item.get('id')}",
        "fonte": "Mercado Livre",
        "tipo": tipo,
        "titulo": item.get("title") or "",
        "marca": _attr(item, "BRAND"),
        "modelo": _attr(item, "MODEL"),
        "versao": _attr(item, "TRIM", "VERSION"),
        "ano": int_ou_none(_attr(item, "VEHICLE_YEAR")),
        "km": int_ou_none(_attr(item, "KILOMETERS")),
        "cor": _attr(item, "COLOR"),
        "cambio": _attr(item, "TRANSMISSION"),
        "combustivel": _attr(item, "FUEL_TYPE"),
        "preco": float(item["price"]) if item.get("price") else None,
        "cidade": cidade,
        "uf": uf,
        "vendedor": "Loja" if (item.get("seller") or {}).get("car_dealer") or item.get("official_store_id") else "Particular",
        "loja": ((item.get("seller") or {}).get("nickname") or "") if (item.get("seller") or {}).get("car_dealer") else "",
        "url": item.get("permalink") or "",
        "foto": foto or None,
        "publicado_em": primeira_data(item, "date_created", "start_time"),
    }


def buscar(cfg):
    resultados = []
    for tipo in cfg.get("tipos", ["Carro", "Moto"]):
        cat = CATEGORIAS[tipo]
        base = _get({"category": cat, "limit": 1})
        sp = next((v["id"] for v in _filtro(base, "state") if "paulo" in v.get("name", "").lower()), None)
        if not sp:
            raise RuntimeError("Não achei o filtro de estado SP no Mercado Livre")
        dados_sp = _get({"category": cat, "state": sp, "limit": 1})
        cidades = [v for v in _filtro(dados_sp, "city") if normalizar(v.get("name")) in _REGIAO]
        for c in cidades:
            offset = 0
            while offset < cfg.get("max_por_cidade", 150):
                d = _get({"category": cat, "state": sp, "city": c["id"], "limit": 50, "offset": offset})
                itens = d.get("results") or []
                resultados += [_converter(i, tipo) for i in itens]
                if len(itens) < 50:
                    break
                offset += 50
                time.sleep(0.5)
            time.sleep(0.5)
    return resultados
