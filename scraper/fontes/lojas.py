"""Estoque direto dos sites das lojas (e das páginas das lojas na Mobiauto).

Cada loja fica cadastrada no config.json, em "lojas". Para adicionar uma loja nova basta
copiar um bloco e trocar nome, cidade e endereço do estoque (veja o README).
"""
import hashlib
import time

from .extrator import extrair
from .http import baixar

# Padrões prontos das plataformas mais usadas pelas lojas da região
PLATAFORMAS = {
    "autocerto": {"padrao_link": r"/Veiculo/[^\"'#?]+/\d+/detalhes", "paginacao": None},
    "boom": {"padrao_link": r"/veiculo/\d+/[^\"'#?]+", "paginacao": "?page={n}"},
    "wordpress": {"padrao_link": r"/car/[^\"'#?]+/", "paginacao": "page/{n}/"},
    "mobiauto": {"padrao_link": r"/comprar/(?:carros|motos)/[^\"'#?]+/detalhes/\d+", "paginacao": "?page={n}"},
}


def _url_pagina(base, paginacao, n):
    if n == 1 or not paginacao:
        return base
    if paginacao.startswith("?"):
        return base + ("&" + paginacao[1:] if "?" in base else paginacao).format(n=n)
    return base.rstrip("/") + "/" + paginacao.format(n=n)


def _buscar_loja(loja):
    plat = PLATAFORMAS.get(loja.get("plataforma", ""), {})
    padrao = loja.get("padrao_link") or plat.get("padrao_link")
    paginacao = loja.get("paginacao", plat.get("paginacao"))
    fonte = loja.get("fonte") or ("Mobiauto" if loja.get("plataforma") == "mobiauto" else "Site da loja")
    vistos, saida = set(), []
    for n in range(1, (loja.get("max_paginas") or 5) + 1):
        url = _url_pagina(loja["url"], paginacao, n)
        html = baixar(url, {"Referer": loja["url"]})
        achados = extrair(html, url, padrao)
        novos = [a for a in achados if a.get("url") not in vistos]
        if not novos:
            break
        for a in novos:
            vistos.add(a.get("url"))
            chave = a.get("id_externo") or a.get("url") or a.get("titulo")
            nome_loja = loja.get("nome") if not loja.get("agregador") else (a.get("loja_ld") or "")
            hid = hashlib.md5(f"{fonte}|{chave}".encode()).hexdigest()[:12]
            saida.append({
                "id": f"loja-{hid}",
                "fonte": fonte,
                "tipo": loja.get("tipo", "Carro"),
                "titulo": a.get("titulo") or "",
                "marca": a.get("marca") or "",
                "modelo": a.get("modelo") or "",
                "versao": a.get("versao") or "",
                "ano": a.get("ano"),
                "km": a.get("km"),
                "cor": a.get("cor") or "",
                "cambio": a.get("cambio") or "",
                "combustivel": "",
                "preco": a.get("preco"),
                "cidade": a.get("cidade") or loja.get("cidade", "Bebedouro"),
                "uf": "SP",
                "vendedor": "Loja" if nome_loja else loja.get("vendedor", "Loja"),
                "loja": nome_loja,
                "url": a.get("url") or loja["url"],
                "foto": a.get("foto"),
                "publicado_em": None,
                "base": f"loja:{loja['nome']}:{loja.get('plataforma', '')}",
            })
        if not paginacao:
            break
        time.sleep(1.5)
    return saida


def buscar(cfg):
    """Retorna (anuncios, status_por_loja)."""
    anuncios, status = [], []
    for loja in cfg:
        if not loja.get("ativo", True):
            continue
        try:
            r = _buscar_loja(loja)
            anuncios += r
            status.append({"loja": loja["nome"], "ok": bool(r), "qtd": len(r), "fonte": loja.get("fonte") or loja.get("plataforma", "site"),
                           "msg": "" if r else "página lida, mas nenhum veículo reconhecido"})
            print(f"  [loja] {loja['nome']}: {len(r)}")
        except Exception as e:  # noqa: BLE001
            status.append({"loja": loja["nome"], "ok": False, "qtd": 0, "msg": f"{type(e).__name__}: {e}"[:160]})
            print(f"  [loja erro] {loja['nome']}: {e}")
        time.sleep(1)
    return anuncios, status
