"""Extrator genérico de estoque de sites de lojas.

Funciona com qualquer site em 3 tentativas, nessa ordem:
  1. Dados estruturados (JSON-LD schema.org: Car, Vehicle, Product, ItemList).
  2. Dados embutidos de apps Next.js/Nuxt (__NEXT_DATA__, __NUXT__): procura objetos com cara de veículo.
  3. Links de detalhe (regex por loja) + texto do "cartão" ao redor: preço, ano, km, cor, foto.
"""
import html as htmllib
import json
import re
import urllib.parse

CORES = ["branco", "branca", "prata", "preto", "preta", "cinza", "vermelho", "vermelha", "azul", "verde",
         "amarelo", "amarela", "marrom", "bege", "dourado", "dourada", "vinho", "laranja", "grafite", "chumbo"]
MARCAS = ["volkswagen", "vw", "fiat", "chevrolet", "gm", "ford", "toyota", "honda", "hyundai", "jeep", "renault",
          "nissan", "peugeot", "citroen", "citroën", "mitsubishi", "kia", "bmw", "mercedes-benz", "mercedes", "audi",
          "volvo", "land rover", "caoa chery", "chery", "byd", "gwm", "ram", "dodge", "mini", "suzuki", "jac",
          "porsche", "yamaha", "shineray", "haojue", "dafra", "kawasaki", "harley-davidson", "triumph", "troller"]
_TAG = re.compile(r"<[^>]+>")
_ESPACO = re.compile(r"\s+")
_PRECO = re.compile(r"R\$\s*([\d.]{3,}(?:,\d{2})?)|\b(\d{1,3}(?:\.\d{3})+,\d{2})\b")
_ANO = re.compile(r"\b((?:19[89]\d|20[0-3]\d))(?:\s*/\s*((?:19[89]\d|20[0-3]\d)))?\b")
_KM = re.compile(r"(?<![\w.])([\d.]{1,9})\s*km\b", re.I)
_IMG = re.compile(r"""<img[^>]+?(?:data-src|data-lazy-src|src)=["']([^"']+\.(?:jpe?g|png|webp)[^"']*)["']""", re.I)


def texto(fragmento: str) -> str:
    fragmento = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", fragmento, flags=re.S | re.I)
    return _ESPACO.sub(" ", htmllib.unescape(_TAG.sub(" ", fragmento))).strip()


def _num(s):
    if s is None:
        return None
    if isinstance(s, (int, float)):
        return float(s)
    s = str(s).strip().split(",")[0].replace(".", "")
    s = re.sub(r"[^\d]", "", s)
    return float(s) if s else None


def _marca_de(titulo: str):
    t = titulo.lower()
    for m in MARCAS:
        if t.startswith(m + " ") or f" {m} " in f" {t} ":
            return {"vw": "Volkswagen", "gm": "Chevrolet", "bmw": "BMW", "byd": "BYD", "gwm": "GWM", "ram": "RAM",
                    "jac": "JAC", "citroën": "Citroën", "caoa chery": "Caoa Chery"}.get(m, m.title())
    return ""


def _titulo_do_slug(url: str) -> str:
    caminho = urllib.parse.urlparse(url).path.strip("/").split("/")
    partes = [p for p in caminho if not p.isdigit() and p.lower() not in ("veiculo", "veiculos", "car", "carro",
              "detalhes", "comprar", "estoque", "carros", "motos")]
    slug = max(partes, key=len) if partes else ""
    return slug.replace("-", " ").replace("_", " ").strip().upper()


def _dados_do_texto(t: str):
    out = {}
    precos = [_num(a or b) for a, b in _PRECO.findall(t)]
    precos = [p for p in precos if p and 1500 <= p <= 5_000_000]
    if precos:
        out["preco"] = max(precos) if len(precos) > 1 and min(precos) < 5000 else precos[0]
    anos = _ANO.findall(t)
    if anos:
        fab, mod = anos[0]
        out["ano"] = int(mod or fab)
    kms = [_num(k) for k in _KM.findall(t)]
    kms = [k for k in kms if k is not None and k < 2_000_000]
    if kms:
        out["km"] = int(kms[0])
    tl = t.lower()
    for c in CORES:
        if re.search(rf"\b{c}\b", tl):
            out["cor"] = c.title()
            break
    if re.search(r"autom[aá]tic|\bcvt\b|\baut\b", tl):
        out["cambio"] = "Automático"
    elif "manual" in tl or "mec" in tl:
        out["cambio"] = "Manual"
    return out


# ---------- 1. JSON-LD ----------
def _jsonld(html_txt, base):
    achados = []
    for bloco in re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', html_txt, re.S | re.I):
        try:
            dado = json.loads(bloco.strip())
        except Exception:  # noqa: BLE001
            continue
        pilha = [dado]
        while pilha:
            d = pilha.pop()
            if isinstance(d, list):
                pilha.extend(d)
                continue
            if not isinstance(d, dict):
                continue
            pilha.extend(v for v in d.values() if isinstance(v, (dict, list)))
            tipo = d.get("@type")
            tipo = " ".join(tipo) if isinstance(tipo, list) else str(tipo or "")
            if not re.search(r"Car|Vehicle|Product|Motorcycle", tipo):
                continue
            oferta = d.get("offers") or {}
            if isinstance(oferta, list):
                oferta = oferta[0] if oferta else {}
            preco = _num(oferta.get("price") if isinstance(oferta, dict) else None)
            nome = d.get("name") or ""
            if not nome or not preco:
                continue
            url = d.get("url") or (oferta.get("url") if isinstance(oferta, dict) else "") or ""
            img = d.get("image")
            if isinstance(img, list):
                img = img[0] if img else None
            if isinstance(img, dict):
                img = img.get("url")
            marca = d.get("brand")
            marca = marca.get("name") if isinstance(marca, dict) else marca
            km = d.get("mileageFromOdometer")
            km = km.get("value") if isinstance(km, dict) else km
            vendedor = oferta.get("seller") if isinstance(oferta, dict) else None
            achados.append({
                "titulo": nome,
                "marca": marca or _marca_de(nome),
                "modelo": d.get("model") if isinstance(d.get("model"), str) else "",
                "versao": d.get("vehicleConfiguration") or "",
                "ano": int(_num(d.get("vehicleModelDate") or d.get("modelDate") or d.get("productionDate")) or 0)
                or (int(_ANO.findall(nome)[-1][0]) if _ANO.findall(nome) else None),
                "km": int(_num(km)) if _num(km) else None,
                "cor": d.get("color") or "",
                "preco": preco,
                "url": urllib.parse.urljoin(base, url) if url else "",
                "foto": urllib.parse.urljoin(base, img) if isinstance(img, str) else None,
                "loja_ld": vendedor.get("name") if isinstance(vendedor, dict) else None,
            })
    return achados


# ---------- 2. dados de app (Next.js / Nuxt) ----------
_CHAVES_PRECO = ("price", "preco", "valor", "salePrice", "priceValue")
_CHAVES_MODELO = ("model", "modelo", "modelName", "makeModel")


def _parece_veiculo(d):
    if not isinstance(d, dict):
        return False
    tem_preco = any(k in d for k in _CHAVES_PRECO)
    tem_modelo = any(k in d for k in _CHAVES_MODELO) or "title" in d or "titulo" in d
    tem_ano = any(k in d for k in ("year", "ano", "modelYear", "yearModel", "anoModelo"))
    return tem_preco and tem_modelo and tem_ano


def _val(v):
    if isinstance(v, dict):
        return v.get("name") or v.get("nome") or v.get("value") or v.get("description") or ""
    return v


def _pega(d, *chaves):
    for k in chaves:
        if k in d and d[k] not in (None, ""):
            return _val(d[k])
    return None


def _json_app(html_txt, base):
    blocos = re.findall(r'<script[^>]*id="__NEXT_DATA__"[^>]*>(.*?)</script>', html_txt, re.S)
    achados = []
    for bloco in blocos:
        try:
            raiz = json.loads(bloco)
        except Exception:  # noqa: BLE001
            continue
        pilha = [raiz]
        while pilha:
            d = pilha.pop()
            if isinstance(d, list):
                pilha.extend(d)
                continue
            if not isinstance(d, dict):
                continue
            if _parece_veiculo(d):
                marca = _pega(d, "make", "brand", "marca", "makeName") or ""
                modelo = _pega(d, *_CHAVES_MODELO) or ""
                versao = _pega(d, "version", "versao", "trim", "versionName") or ""
                titulo = _pega(d, "title", "titulo") or f"{marca} {modelo} {versao}".strip()
                url = _pega(d, "url", "link", "permalink", "slug") or ""
                foto = _pega(d, "image", "imageUrl", "photo", "thumbnail", "foto", "mainImage")
                if isinstance(foto, list):
                    foto = foto[0] if foto else None
                if isinstance(foto, dict):
                    foto = foto.get("url") or foto.get("src")
                loja = _pega(d, "dealer", "dealerName", "store", "storeName", "loja", "seller")
                achados.append({
                    "id_externo": str(_pega(d, "id", "dealId", "uniqueId") or ""),
                    "titulo": str(titulo),
                    "marca": str(marca),
                    "modelo": str(modelo),
                    "versao": str(versao),
                    "ano": int(_num(_pega(d, "modelYear", "yearModel", "anoModelo", "year", "ano")) or 0) or None,
                    "km": int(_num(_pega(d, "km", "mileage", "odometer", "quilometragem")) or 0) or None,
                    "cor": str(_pega(d, "color", "cor", "colorName") or ""),
                    "preco": _num(_pega(d, *_CHAVES_PRECO)),
                    "cidade": str(_pega(d, "city", "cidade", "cityName") or ""),
                    "url": urllib.parse.urljoin(base, str(url)) if url else "",
                    "foto": urllib.parse.urljoin(base, foto) if isinstance(foto, str) else None,
                    "loja_ld": str(loja) if isinstance(loja, str) else None,
                })
            else:
                pilha.extend(v for v in d.values() if isinstance(v, (dict, list)))
    return achados


# ---------- 3. links + cartões ----------
def _cartoes(html_txt, base, padrao_link):
    rx = re.compile(r"""href=["']((?:https?://[^"']*)?""" + padrao_link + r""")["']""", re.I)
    primeiro, ultimo = {}, {}
    for m in rx.finditer(html_txt):
        url = urllib.parse.urljoin(base, htmllib.unescape(m.group(1)))
        primeiro.setdefault(url, m.start())
        ultimo[url] = m.end()
    ordem = sorted(primeiro.items(), key=lambda x: x[1])
    achados = []
    for i, (url, pos) in enumerate(ordem):
        fim = ordem[i + 1][1] if i + 1 < len(ordem) else min(len(html_txt), pos + 6000)
        # olha um pouco para trás (foto/título antes do link), mas nunca dentro do cartão anterior
        ini = max(0, pos - 600)
        if i > 0:
            ini = max(ini, ultimo[ordem[i - 1][0]])
        frente = html_txt[pos:fim]
        trecho = html_txt[ini:fim]
        dados = _dados_do_texto(texto(frente))
        if "preco" not in dados:
            dados = _dados_do_texto(texto(trecho))
        titulo = _titulo_do_slug(url)
        ano_slug = _ANO.findall(titulo)
        if ano_slug:
            dados["ano"] = int(ano_slug[-1][1] or ano_slug[-1][0])
        m_img = _IMG.search(trecho)
        achados.append({
            "titulo": titulo,
            "marca": _marca_de(titulo) or _marca_de(texto(trecho)),
            "url": url,
            "foto": urllib.parse.urljoin(base, m_img.group(1)) if m_img else None,
            **dados,
        })
    return achados


def extrair(html_txt: str, base: str, padrao_link: str | None = None):
    for metodo in (_jsonld, _json_app):
        r = [a for a in metodo(html_txt, base) if a.get("preco")]
        if len(r) >= 2:
            return r
    if padrao_link:
        return _cartoes(html_txt, base, padrao_link)
    return []
