"""Roda todas as fontes, calcula a distância até Bebedouro, junta com o histórico e grava o JSON do painel.

Uso:  python -m scraper.main          (busca real)
      python -m scraper.main --demo   (gera dados de exemplo, sem internet)
"""
import json
import os
import sys
import traceback
from datetime import datetime, timedelta, timezone

from .cidades import Localizador, haversine_km, normalizar
from .fontes import lojas, mercadolivre, mobiauto, olx, webmotors
from . import pedidos

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAIDA = os.path.join(RAIZ, "docs", "data", "anuncios.json")
CACHE = os.path.join(RAIZ, "docs", "data", "geocache.json")
HIST = os.path.join(RAIZ, "data", "historico.json")
BASES = os.path.join(RAIZ, "data", "bases.json")  # fontes/cidades/lojas que já tiveram a 1ª leitura (estoque inicial)
BRT = timezone(timedelta(hours=-3))


def carregar(caminho, padrao):
    try:
        with open(caminho, encoding="utf-8") as f:
            return json.load(f)
    except Exception:  # noqa: BLE001
        return padrao


def rodar_fontes(cfg, origem):
    fontes = cfg["fontes"]
    tarefas = []
    if fontes.get("olx", {}).get("ativo"):
        tarefas.append(("OLX", lambda: olx.buscar(fontes["olx"])))
    if fontes.get("webmotors", {}).get("ativo"):
        wm = dict(fontes["webmotors"], raio_km=cfg["raio_km"])
        tarefas.append(("Webmotors", lambda: webmotors.buscar(wm, origem)))
    if fontes.get("mobiauto", {}).get("ativo"):
        tarefas.append(("Mobiauto", lambda: mobiauto.buscar(fontes["mobiauto"])))
    if fontes.get("mercadolivre", {}).get("ativo") and os.environ.get("ML_ACCESS_TOKEN"):
        tarefas.append(("Mercado Livre", lambda: mercadolivre.buscar(fontes["mercadolivre"])))

    anuncios, status = [], []
    status_lojas = []
    if cfg.get("lojas"):
        try:
            r, status_lojas = lojas.buscar(cfg["lojas"])
            anuncios += r
            ok = sum(1 for s in status_lojas if s["ok"])
            status.append({"fonte": "Lojas e agregadores", "ok": ok > 0, "qtd": len(r),
                           "msg": f"{ok} de {len(status_lojas)} páginas de loja lidas"})
        except Exception as e:  # noqa: BLE001
            status.append({"fonte": "Lojas e agregadores", "ok": False, "qtd": 0, "msg": str(e)[:200]})
    for nome, fn in tarefas:
        try:
            achados = fn()
            anuncios += achados
            status.append({"fonte": nome, "ok": True, "qtd": len(achados), "msg": ""})
            print(f"[ok] {nome}: {len(achados)} anúncios")
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            status.append({"fonte": nome, "ok": False, "qtd": 0, "msg": f"{type(e).__name__}: {e}"[:200]})
            print(f"[erro] {nome}: {e}")
    return anuncios, status, status_lojas


PALAVRAS_LOJA = {"veiculos", "veiculo", "veic", "grupo", "multimarcas", "ltda", "seminovos", "automoveis",
                 "auto", "car", "cars", "comercio", "de", "e", "da", "do", "me", "eireli"}
PRIORIDADE = ["Site da loja", "Webmotors", "Mobiauto", "iCarros", "CarroSP", "OLX", "Mercado Livre"]


def token_loja(nome):
    for p in normalizar(nome).replace("'", " ").replace(".", " ").split():
        if p not in PALAVRAS_LOJA and len(p) >= 3:
            return p
    return ""


def palavras_modelo(a):
    t = normalizar(" ".join([a.get("modelo") or "", a.get("titulo") or ""]))
    marca = normalizar(a.get("marca") or "")
    return {w for w in t.split() if len(w) >= 3 and not w.replace(".", "").isdigit() and w not in marca.split()
            and w not in ("flex", "manual", "automatico", "aut", "turbo", "sedan", "hatch", "cabine")}


def agrupar_duplicados(lista):
    """O mesmo carro anunciado em vários sites vira um cartão só, com links 'também em'."""
    baldes = {}
    for a in lista:
        if a.get("ano") and a.get("preco"):
            baldes.setdefault((a["ano"], int(a["preco"]), normalizar(a.get("cidade"))), []).append(a)
    removidos = set()
    for itens in baldes.values():
        if len(itens) < 2:
            continue
        itens.sort(key=lambda x: PRIORIDADE.index(x["fonte"]) if x["fonte"] in PRIORIDADE else 99)
        for i, base in enumerate(itens):
            if base["id"] in removidos:
                continue
            pb = palavras_modelo(base)
            for outro in itens[i + 1:]:
                if outro["id"] in removidos or outro["fonte"] == base["fonte"]:
                    continue
                if pb & palavras_modelo(outro):
                    removidos.add(outro["id"])
                    # só é novidade se for novo em todos os sites onde aparece
                    if not outro.get("data_ref") or not base.get("data_ref"):
                        base["data_ref"] = None
                    else:
                        base["data_ref"] = min(base["data_ref"], outro["data_ref"])
                    base.setdefault("tambem_em", []).append({"fonte": outro["fonte"], "url": outro["url"]})
                    for campo in ("loja", "foto", "km", "cor", "versao", "cambio", "telefone"):
                        if not base.get(campo) and outro.get(campo):
                            base[campo] = outro[campo]
    return [a for a in lista if a["id"] not in removidos]


def main(demo=False):
    cfg = carregar(os.path.join(RAIZ, "config.json"), None)
    origem = (cfg["origem"]["lat"], cfg["origem"]["lon"])
    raio = cfg["raio_km"]
    agora = datetime.now(BRT)
    agora_iso = agora.isoformat(timespec="seconds")

    if demo:
        from .demo import gerar
        status_lojas = []
        novos, status = gerar(), [{"fonte": "Demonstração", "ok": True, "qtd": 0, "msg": "dados de exemplo"}]
        status[0]["qtd"] = len(novos)
    else:
        novos, status, status_lojas = rodar_fontes(cfg, origem)

    loc = Localizador(CACHE, permitir_online=not demo)
    antigo = carregar(HIST, [])
    bases_conhecidas = set(carregar(BASES, []))
    banco = {a["id"]: a for a in antigo}
    fontes_ok = {s["fonte"] for s in status if s["ok"]}

    vistos = set()
    for a in novos:
        if not a.get("id") or a["id"] in vistos:
            continue
        coords = tuple(a["coords"]) if a.get("coords") else loc.coordenadas(a.get("cidade"), a.get("uf"))
        dist = round(haversine_km(origem, coords), 1) if coords else None
        if dist is not None and dist > raio:
            continue
        a["distancia_km"] = dist
        vistos.add(a["id"])
        anterior = banco.get(a["id"])
        a["primeiro_visto"] = anterior["primeiro_visto"] if anterior else agora_iso
        # Na 1ª rodada tudo é "visto agora": isso é estoque antigo, não novidade.
        # Depois dela, só entra como novo o que aparecer de fato numa rodada seguinte.
        base = a.get("base") or a.get("fonte")
        if base not in bases_conhecidas:
            # 1ª vez que lemos esta loja/cidade: tudo que está lá é estoque que já existia, não novidade
            a["estoque_inicial"] = True
        else:
            a["estoque_inicial"] = anterior.get("estoque_inicial", False) if anterior else False
        if not a.get("publicado_em") and anterior and anterior.get("publicado_em"):
            a["publicado_em"] = anterior["publicado_em"]
        if a.get("publicado_em"):
            a["data_ref"] = a["publicado_em"]
        elif not a["estoque_inicial"] and not a.get("parcial"):
            a["data_ref"] = a["primeiro_visto"]
        else:
            a["data_ref"] = None  # anúncio antigo, data desconhecida
        if anterior and anterior.get("preco") and a.get("preco") and a["preco"] < anterior["preco"]:
            a["preco_anterior"] = anterior["preco"]
        elif anterior and anterior.get("preco_anterior"):
            a["preco_anterior"] = anterior["preco_anterior"]
        a["ultimo_visto"] = agora_iso
        banco[a["id"]] = a

    # remove anúncios que sumiram das buscas há vários dias (provavelmente vendidos)
    limite = agora - timedelta(days=cfg.get("dias_para_remover_anuncio_sumido", 3))
    finais = []
    for a in banco.values():
        fonte_rodou = a["fonte"] in fontes_ok
        ultimo = datetime.fromisoformat(a["ultimo_visto"])
        if fonte_rodou and ultimo < limite:
            continue
        finais.append(a)

    # telefones das lojas e marcação do seu próprio estoque
    contatos = {}
    for lj in cfg.get("lojas", []):
        if lj.get("telefone") and not lj.get("agregador"):
            contatos[token_loja(lj["nome"])] = lj["telefone"]
    for nome, tel in (cfg.get("contatos_lojas") or {}).items():
        contatos[token_loja(nome)] = tel
    minha = token_loja(cfg.get("minha_loja") or "")
    for a in finais:
        tk = token_loja(a.get("loja") or "")
        a["telefone"] = contatos.get(tk) or a.get("telefone")
        a["minha_loja"] = bool(minha and tk == minha)
        a.pop("tambem_em", None)

    finais.sort(key=lambda a: (a.get("data_ref") or ""), reverse=True)
    for a in novos:
        if a.get("id") in vistos:
            bases_conhecidas.add(a.get("base") or a.get("fonte"))
    os.makedirs(os.path.dirname(BASES), exist_ok=True)
    with open(BASES, "w", encoding="utf-8") as f:
        json.dump(sorted(b for b in bases_conhecidas if b), f, ensure_ascii=False)
    # No painel só entra o que foi CONFIRMADO no ar nesta rodada (está no site agora).
    # Anúncio que sumiu do site, ou de site que falhou agora, não aparece: nada de relatório falso.
    confirmados = [dict(a) for a in finais if a.get("ultimo_visto") == agora_iso]
    painel = agrupar_duplicados(confirmados)
    os.makedirs(os.path.dirname(HIST), exist_ok=True)
    with open(HIST, "w", encoding="utf-8") as f:
        json.dump(finais, f, ensure_ascii=False, separators=(",", ":"))
    if not demo:
        try:
            st = pedidos.conferir(painel)
            status.append({"fonte": "Pedidos de clientes", "ok": st["ok"], "qtd": st["avisos"], "msg": st["msg"]})
        except Exception as e:  # noqa: BLE001
            print(f"[pedidos] erro: {e}")
    loc.salvar()
    os.makedirs(os.path.dirname(SAIDA), exist_ok=True)
    with open(SAIDA, "w", encoding="utf-8") as f:
        json.dump(
            {
                "atualizado_em": agora_iso,
                "origem": cfg["origem"],
                "raio_km": raio,
                "fontes": status,
                "lojas_status": status_lojas,
                "anuncios": painel,
            },
            f,
            ensure_ascii=False,
            separators=(",", ":"),
        )
    print(f"Total: {len(finais)} anúncios, {len(painel)} veículos únicos (até {raio} km)")


if __name__ == "__main__":
    main(demo="--demo" in sys.argv)
