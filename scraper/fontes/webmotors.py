"""Webmotors: usa a mesma API JSON que o site usa, com busca por raio (localizacao=lat x lon x km)."""
import re
import time
import unicodedata
import urllib.parse

from .http import baixar_json, int_ou_none, preco_num, primeira_data


def _slug(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-") or "x"


def _uf(estado):
    m = re.search(r"\(([A-Z]{2})\)", estado or "")
    if m:
        return m.group(1)
    return "SP" if not estado or "paulo" in estado.lower() else estado[:2].upper()


def _val(x):
    return x.get("Value") if isinstance(x, dict) else (x or "")


def _converter(r, tipo):
    spec = r.get("Specification") or {}
    seller = r.get("Seller") or {}
    marca, modelo, versao = _val(spec.get("Make")), _val(spec.get("Model")), _val(spec.get("Version"))
    ano = int_ou_none(spec.get("YearModel")) or int_ou_none(spec.get("YearFabrication"))
    uid = r.get("UniqueId")
    portas = spec.get("NumberPorts") or "4"
    url = (
        f"https://www.webmotors.com.br/comprar/{_slug(marca)}/{_slug(modelo)}/{_slug(versao)}/"
        f"{portas}-portas/{spec.get('YearFabrication') or ano}-{ano}/{uid}"
    )
    fotos = (r.get("Media") or {}).get("Photos") or []
    foto = None
    if fotos and fotos[0].get("PhotoPath"):
        foto = "https://image.webmotors.com.br/_fotos/anunciousados/gigante/" + fotos[0]["PhotoPath"]
    cor = spec.get("Color") or {}
    tipo_vend = str(seller.get("SellerType") or "")
    return {
        "id": f"wm-{uid}",
        "fonte": "Webmotors",
        "tipo": tipo,
        "titulo": spec.get("Title") or f"{marca} {modelo} {versao}".strip(),
        "marca": marca,
        "modelo": modelo,
        "versao": versao,
        "ano": ano,
        "km": int_ou_none(spec.get("Odometer")),
        "cor": cor.get("Primary") if isinstance(cor, dict) else str(cor or ""),
        "cambio": spec.get("Transmission") or "",
        "combustivel": "",
        "preco": preco_num((r.get("Prices") or {}).get("Price")),
        "cidade": seller.get("City") or "",
        "uf": _uf(seller.get("State")),
        "vendedor": "Particular" if tipo_vend.upper() in ("PF", "P", "PARTICULAR") else "Loja",
        "loja": "" if tipo_vend.upper() in ("PF", "P", "PARTICULAR") else (seller.get("FantasyName") or ""),
        "url": url,
        "foto": foto,
        "publicado_em": primeira_data(r, "PublishDate", "ListingDate", "CreatedDate", "DateCreated", "InsertDate",
                                      "DataPublicacao", "DataCadastro"),
    }


def buscar(cfg, origem):
    lat, lon = origem
    raio = cfg.get("raio_km", 100)
    resultados = []
    for tipo, rota in (("Carro", "car"), ("Moto", "bike")):
        if tipo not in cfg.get("tipos", ["Carro", "Moto"]):
            continue
        pasta = "carros" if rota == "car" else "motos"
        for pagina in range(1, cfg.get("paginas", 80) + 1):
            site = (
                f"https://www.webmotors.com.br/{pasta}/estoque?"
                f"localizacao={lat}x{lon}x{raio}km&tipoveiculo={pasta}&o=8&page={pagina}"
            )
            api = (
                f"https://www.webmotors.com.br/api/search/{rota}?url="
                + urllib.parse.quote(site, safe="")
                + f"&actualPage={pagina}&displayPerPage=24&order=8&showMenu=true&showCount=true&showBreadCrumb=true"
            )
            dados = baixar_json(api, {"Referer": "https://www.webmotors.com.br/", "Accept": "application/json"})
            lista = dados.get("SearchResults") or []
            if not lista:
                break
            resultados += [_converter(r, tipo) for r in lista]
            time.sleep(2)
    return resultados
