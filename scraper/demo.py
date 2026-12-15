"""Dados de exemplo para testar o painel sem internet."""
import random
from datetime import datetime, timedelta, timezone

MODELOS = [
    ("Carro", "Volkswagen", "Gol", ["1.0 MPI", "1.6 MSI Trendline"]),
    ("Carro", "Fiat", "Strada", ["Freedom 1.3 CD", "Volcano 1.3 CD", "Endurance 1.4"]),
    ("Carro", "Chevrolet", "Onix", ["1.0 LT", "1.0 Turbo Premier"]),
    ("Carro", "Toyota", "Corolla", ["2.0 XEi", "1.8 GLi"]),
    ("Carro", "Hyundai", "HB20", ["1.0 Sense", "1.0 Comfort Plus"]),
    ("Carro", "Fiat", "Toro", ["Freedom 1.8", "Volcano 2.0 Diesel 4x4"]),
    ("Carro", "Jeep", "Renegade", ["Longitude 1.8", "Sport 1.3 T270"]),
    ("Carro", "Ford", "Ranger", ["XLS 2.2 Diesel", "Limited 3.2"]),
    ("Moto", "Honda", "CG 160", ["Fan", "Titan", "Start"]),
    ("Moto", "Yamaha", "Fazer 250", ["ABS"]),
    ("Moto", "Honda", "Biz 125", ["ES"]),
    ("Caminhão", "Volkswagen", "Delivery", ["9.170"]),
]
CORES = ["Branco", "Prata", "Preto", "Cinza", "Vermelho", "Azul"]
CIDADES = ["Bebedouro", "Monte Azul Paulista", "Pirangi", "Viradouro", "Terra Roxa", "Colina", "Jaboticabal",
           "Barretos", "Olímpia", "Catanduva", "Monte Alto", "Pitangueiras", "Taquaritinga", "Sertãozinho",
           "Ribeirão Preto", "Matão", "Guaíra", "São José do Rio Preto"]
FONTES = ["OLX", "Webmotors", "Mercado Livre", "Site da loja", "Mobiauto", "iCarros"]
LOJAS = ["D'Thales Veículos", "Eldorado Veículos", "Claudião Veículos", "Gustavo Alexandre Multimarcas",
         "Karrão Veículos", "KsR Veículos", "Vecol Seminovos", "Videira Veículos", "Barretos Motors", "Auto Center Catanduva"]


def gerar(qtd=90, semente=7):
    r = random.Random(semente)
    out = []
    for i in range(qtd):
        tipo, marca, modelo, versoes = r.choice(MODELOS)
        versao = r.choice(versoes)
        ano = r.randint(2008, 2024)
        base = {"Carro": 60000, "Moto": 14000, "Caminhão": 150000}[tipo]
        preco = round(base * (0.55 + (ano - 2008) * 0.07) * r.uniform(0.7, 1.4), -2)
        out.append({
            "id": f"demo-{i}",
            "fonte": r.choice(FONTES),
            "tipo": tipo,
            "titulo": f"{marca} {modelo} {versao} {ano}",
            "marca": marca, "modelo": modelo, "versao": versao, "ano": ano,
            "km": r.randint(5, 180) * 1000,
            "cor": r.choice(CORES),
            "cambio": r.choice(["Manual", "Automático"]),
            "combustivel": "Flex",
            "preco": preco,
            "cidade": r.choice(CIDADES), "uf": "SP",
            "vendedor": r.choice(["Particular", "Loja", "Loja"]),
            "url": "https://www.olx.com.br/",
            "foto": None,
            "publicado_em": None,
        })
    for a in out:
        if a["vendedor"] == "Loja":
            a["loja"] = r.choice(LOJAS)
            if a["loja"] in LOJAS[:8]:
                a["cidade"] = "Bebedouro"
        else:
            a["loja"] = ""
            a["fonte"] = r.choice(["OLX", "Mercado Livre"])
    agora = datetime.now(timezone(timedelta(hours=-3)))
    for a in out:
        sorte = r.random()
        if sorte < 0.3:    # publicado hoje
            d = agora - timedelta(minutes=r.randint(5, 60 * max(1, agora.hour)))
        elif sorte < 0.6:  # últimos dias
            d = agora - timedelta(days=r.randint(1, 9), hours=r.randint(0, 12))
        else:              # estoque antigo sem data
            d = None
        a["publicado_em"] = d.isoformat(timespec="seconds") if d else None
    extras = []
    for a in out[::7]:  # mesmo carro anunciado em outro site
        b = dict(a, id=a["id"] + "-dup", fonte="OLX" if a["fonte"] != "OLX" else "Webmotors", url="https://www.webmotors.com.br/")
        extras.append(b)
    return out + extras
