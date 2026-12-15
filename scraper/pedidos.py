"""Pedidos de clientes: confere cada pedido contra os anúncios no ar e avisa no celular (app ntfy).

Os pedidos (nome e telefone dos clientes) ficam em docs/data/pedidos.enc, CRIPTOGRAFADOS com a senha
que só você sabe. O robô lê com a senha guardada no segredo PEDIDOS_SENHA do GitHub.
Ninguém que abrir o repositório consegue ver os dados dos clientes.
"""
import base64
import hashlib
import json
import os
import unicodedata
import urllib.request

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARQ_PEDIDOS = os.path.join(RAIZ, "docs", "data", "pedidos.enc")
ARQ_AVISADOS = os.path.join(RAIZ, "data", "avisados.json")
ITERACOES = 200_000


def norm(s):
    s = unicodedata.normalize("NFD", str(s or ""))
    return "".join(c for c in s if unicodedata.category(c) != "Mn").lower().strip()


def _chave(senha: str, sal: bytes) -> bytes:
    return hashlib.pbkdf2_hmac("sha256", senha.encode(), sal, ITERACOES, 32)


def descriptografar(pacote: dict, senha: str):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    sal, iv, ct = (base64.b64decode(pacote[k]) for k in ("salt", "iv", "ct"))
    return json.loads(AESGCM(_chave(senha, sal)).decrypt(iv, ct, None))


def criptografar(dados, senha: str) -> dict:  # usado nos testes
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    sal, iv = os.urandom(16), os.urandom(12)
    ct = AESGCM(_chave(senha, sal)).encrypt(iv, json.dumps(dados).encode(), None)
    return {"v": 1, "salt": base64.b64encode(sal).decode(), "iv": base64.b64encode(iv).decode(),
            "ct": base64.b64encode(ct).decode()}


def _num(v, padrao):
    try:
        return float(v) if str(v).strip() != "" else padrao
    except Exception:  # noqa: BLE001
        return padrao


def combina(e: dict, a: dict) -> bool:
    """Mesma regra dos filtros do painel (sem o filtro de período)."""
    tipos, fontes = set(e.get("tipos") or []), set(e.get("fontes") or [])
    if tipos and a.get("tipo") not in tipos:
        return False
    if fontes and a.get("fonte") not in fontes and not any(t["fonte"] in fontes for t in a.get("tambem_em") or []):
        return False
    if e.get("fMarca") and norm(a.get("marca")) != e["fMarca"]:
        return False
    if e.get("fModelo") and norm(a.get("modelo")) != e["fModelo"]:
        return False
    v = norm(e.get("fVersao"))
    if v and v not in norm(f"{a.get('versao')} {a.get('titulo')}"):
        return False
    if e.get("fCor") and a.get("cor") and not norm(a.get("cor")).startswith(norm(e["fCor"])[:4]):
        return False
    if e.get("fCambio") and a.get("cambio") and norm(a.get("cambio"))[:4] != norm(e["fCambio"])[:4]:
        return False
    if e.get("fVend") and a.get("vendedor") != e["fVend"]:
        return False
    if e.get("fLoja") and a.get("loja") != e["fLoja"]:
        return False
    if e.get("fSemMinha") and a.get("minha_loja"):
        return False
    ano_min, ano_max = _num(e.get("fAnoMin"), 0), _num(e.get("fAnoMax"), 9999)
    if a.get("ano") and not (ano_min <= a["ano"] <= ano_max):
        return False
    if not a.get("ano") and (ano_min or ano_max < 9999):
        return False
    p_min, p_max = _num(e.get("fPrecoMin"), 0), _num(e.get("fPrecoMax"), float("inf"))
    if a.get("preco") is not None and not (p_min <= a["preco"] <= p_max):
        return False
    if a.get("preco") is None and (p_min or p_max < float("inf")):
        return False
    if a.get("km") is not None and a["km"] > _num(e.get("fKm"), float("inf")):
        return False
    if a.get("distancia_km") is not None and a["distancia_km"] > _num(e.get("fRaio"), 100):
        return False
    palavras = norm(e.get("q")).split()
    if palavras:
        t = norm(" ".join(str(a.get(k) or "") for k in ("titulo", "marca", "modelo", "versao", "combustivel", "cidade", "loja", "ano")))
        if not all(p in t for p in palavras):
            return False
    return True


def _brl(v):
    return "preço não informado" if v is None else "R$ " + f"{v:,.0f}".replace(",", ".")


def notificar(topico: str, titulo: str, msg: str, link: str, clique: str):
    corpo = json.dumps({"topic": topico, "title": titulo, "message": msg, "click": link or clique,
                        "tags": ["car", "bell"], "priority": 4,
                        "actions": [{"action": "view", "label": "Ver anúncio", "url": link or clique},
                                    {"action": "view", "label": "Abrir painel", "url": clique}]}).encode()
    req = urllib.request.Request("https://ntfy.sh", data=corpo, headers={"Content-Type": "application/json"})
    urllib.request.urlopen(req, timeout=20).read()


def conferir(anuncios: list):
    senha = os.environ.get("PEDIDOS_SENHA")
    if not senha or not os.path.exists(ARQ_PEDIDOS):
        print("[pedidos] sem pedidos ou sem senha configurada — pulando")
        return {"ok": True, "msg": "sem pedidos configurados", "avisos": 0}
    try:
        with open(ARQ_PEDIDOS, encoding="utf-8") as f:
            dados = descriptografar(json.load(f), senha)
    except Exception as e:  # noqa: BLE001
        print(f"[pedidos] não consegui abrir os pedidos: {e}")
        return {"ok": False, "msg": "senha dos pedidos não confere", "avisos": 0}

    topico = (dados.get("config") or {}).get("ntfy")
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    painel = f"https://{repo.split('/')[0]}.github.io/{repo.split('/')[-1]}/" if "/" in repo else ""
    try:
        with open(ARQ_AVISADOS, encoding="utf-8") as f:
            avisados = set(json.load(f))
    except Exception:  # noqa: BLE001
        avisados = set()

    enviados = 0
    for ped in dados.get("pedidos", []):
        if ped.get("status") == "atendido" or ped.get("resultado") == "Venda realizada":
            continue
        criado = ped.get("criado_em") or ""
        for a in anuncios:
            # só avisa carro que entrou DEPOIS do pedido (o que já existia aparece no painel na hora de salvar)
            if not a.get("data_ref") or a["data_ref"] <= criado:
                continue
            marca = hashlib.sha1(f"{ped['id']}|{a['id']}".encode()).hexdigest()[:16]
            if marca in avisados or not combina(ped.get("estado") or {}, a):
                continue
            avisados.add(marca)
            if not topico:
                continue
            titulo = f"🚗 Achei para {ped.get('nome') or 'cliente'}" + (f" ({ped['vendedor'].title()})" if ped.get("vendedor") and ped["vendedor"] != "Outro" else "")
            loja = a.get("loja") or "Particular"
            msg = (f"{a.get('titulo')} {a.get('ano') or ''} — {_brl(a.get('preco'))}\n"
                   f"{loja} · {a.get('cidade') or ''} ({round(a['distancia_km']) if a.get('distancia_km') is not None else '?'} km)\n"
                   f"Cliente: {ped.get('nome') or ''} {ped.get('telefone') or ''}\n"
                   f"Pedido: {ped.get('descricao') or ''}")
            try:
                notificar(topico, titulo, msg, a.get("url"), painel)
                enviados += 1
            except Exception as e:  # noqa: BLE001
                print(f"[pedidos] falha ao notificar: {e}")
                avisados.discard(marca)

    os.makedirs(os.path.dirname(ARQ_AVISADOS), exist_ok=True)
    with open(ARQ_AVISADOS, "w", encoding="utf-8") as f:
        json.dump(sorted(avisados), f)
    print(f"[pedidos] {enviados} notificações enviadas")
    return {"ok": True, "msg": f"{enviados} avisos enviados", "avisos": enviados}
