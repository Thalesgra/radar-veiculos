"""Coordenadas aproximadas das cidades ao redor de Bebedouro-SP e cálculo de distância.

Cidades fora desta lista são localizadas automaticamente (OpenStreetMap/Nominatim)
e guardadas em docs/data/geocache.json para não consultar de novo.
"""
import json
import math
import os
import time
import unicodedata
import urllib.parse
import urllib.request

CIDADES = {
    "Bebedouro": (-20.9494, -48.4792),
    "Taquaral": (-21.0733, -48.4128),
    "Monte Azul Paulista": (-20.9065, -48.6413),
    "Pirangi": (-21.0886, -48.6578),
    "Taiaçu": (-21.1431, -48.5128),
    "Taiúva": (-21.1239, -48.4528),
    "Viradouro": (-20.8734, -48.2969),
    "Terra Roxa": (-20.7870, -48.3314),
    "Pitangueiras": (-21.0094, -48.2219),
    "Jaborandi": (-20.6886, -48.4114),
    "Colina": (-20.7114, -48.5411),
    "Jaboticabal": (-21.2550, -48.3222),
    "Monte Alto": (-21.2611, -48.4964),
    "Vista Alegre do Alto": (-21.1708, -48.6286),
    "Paraíso": (-21.0161, -48.7761),
    "Embaúba": (-20.9796, -48.8325),
    "Cajobi": (-20.8800, -48.8089),
    "Severínia": (-20.8108, -48.8054),
    "Palmares Paulista": (-21.0854, -48.8037),
    "Ariranha": (-21.1872, -48.7872),
    "Fernando Prestes": (-21.2661, -48.6874),
    "Santa Adélia": (-21.2428, -48.8042),
    "Novais": (-20.9893, -48.9141),
    "Pindorama": (-21.1858, -48.9086),
    "Barretos": (-20.5531, -48.5698),
    "Barrinha": (-21.1936, -48.1636),
    "Taquaritinga": (-21.4049, -48.5103),
    "Cândido Rodrigues": (-21.3275, -48.6328),
    "Guariba": (-21.3594, -48.2283),
    "Olímpia": (-20.7372, -48.9147),
    "Pontal": (-21.0225, -48.0372),
    "Catanduva": (-21.1314, -48.9770),
    "Santa Ernestina": (-21.4617, -48.3953),
    "Tabapuã": (-20.9636, -49.0319),
    "Sertãozinho": (-21.1378, -47.9903),
    "Catiguá": (-21.0514, -49.0617),
    "Elisiário": (-21.1678, -49.1144),
    "Dumont": (-21.2364, -47.9733),
    "Morro Agudo": (-20.7314, -48.0578),
    "Pradópolis": (-21.3594, -48.0656),
    "Dobrada": (-21.5167, -48.3936),
    "Motuca": (-21.5100, -48.1530),
    "Uchoa": (-20.9511, -49.1756),
    "Guaraci": (-20.4975, -48.9447),
    "Itajobi": (-21.3125, -49.0628),
    "Marapoama": (-21.2586, -49.1300),
    "Guaíra": (-20.3196, -48.3110),
    "Ribeirão Preto": (-21.1775, -47.8103),
    "Sales Oliveira": (-20.7697, -47.8378),
    "Matão": (-21.6025, -48.3658),
    "Ibirá": (-21.0797, -49.2408),
    "Altair": (-20.5242, -49.0572),
    "Guatapará": (-21.4944, -48.0378),
    "Itápolis": (-21.5942, -48.8149),
    "Jardinópolis": (-21.0178, -47.7639),
    "Rincão": (-21.5869, -48.0711),
    "Guará": (-20.4283, -47.8242),
    "Urupês": (-21.2017, -49.2903),
    "Orlândia": (-20.7169, -47.8853),
    "Colômbia": (-20.1761, -48.6889),
    "Ipuã": (-20.4381, -48.0122),
    "Tabatinga": (-21.7239, -48.6875),
    "Cravinhos": (-21.3403, -47.7292),
    "Santa Lúcia": (-21.6850, -48.0883),
    "Nova Europa": (-21.7783, -48.5608),
    "Américo Brasiliense": (-21.7286, -48.1114),
    "Batatais": (-20.8911, -47.5853),
    "São José do Rio Preto": (-20.8113, -49.3758),
    "Borborema": (-21.6197, -49.0733),
    "Novo Horizonte": (-21.4681, -49.2203),
    "Ibitinga": (-21.7578, -48.8286),
    "Araraquara": (-21.7845, -48.1780),
    "São Joaquim da Barra": (-20.5811, -47.8547),
    "Miguelópolis": (-20.1794, -48.0319),
    "Gavião Peixoto": (-21.8394, -48.4956),
    "Icém": (-20.3417, -49.1956),
    "Irapuã": (-21.2794, -49.4164),
}


def normalizar(nome: str) -> str:
    nome = unicodedata.normalize("NFKD", nome or "").encode("ascii", "ignore").decode()
    return " ".join(nome.lower().replace("-", " ").split())


_INDICE = {normalizar(k): (k, v) for k, v in CIDADES.items()}


def haversine_km(a, b):
    lat1, lon1 = map(math.radians, a)
    lat2, lon2 = map(math.radians, b)
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


class Localizador:
    def __init__(self, cache_path: str, permitir_online: bool = True):
        self.cache_path = cache_path
        self.permitir_online = permitir_online
        self.consultas = 0
        try:
            with open(cache_path, encoding="utf-8") as f:
                self.cache = json.load(f)
        except Exception:
            self.cache = {}

    def coordenadas(self, cidade: str, uf: str = "SP"):
        if not cidade:
            return None
        chave = normalizar(cidade)
        if chave in _INDICE:
            return _INDICE[chave][1]
        chave_uf = f"{chave}|{(uf or '').upper()}"
        if chave_uf in self.cache:
            c = self.cache[chave_uf]
            return tuple(c) if c else None
        if not self.permitir_online or self.consultas >= 25:
            return None
        self.consultas += 1
        coords = None
        try:
            q = urllib.parse.urlencode({"city": cidade, "state": uf or "", "country": "Brasil", "format": "json", "limit": 1})
            req = urllib.request.Request(
                "https://nominatim.openstreetmap.org/search?" + q,
                headers={"User-Agent": "buscador-veiculos-bebedouro/1.0"},
            )
            with urllib.request.urlopen(req, timeout=15) as r:
                dados = json.load(r)
            if dados:
                coords = (float(dados[0]["lat"]), float(dados[0]["lon"]))
            time.sleep(1.1)  # regra de uso do Nominatim: 1 consulta por segundo
        except Exception:
            return None
        self.cache[chave_uf] = list(coords) if coords else None
        return coords

    def salvar(self):
        os.makedirs(os.path.dirname(self.cache_path), exist_ok=True)
        with open(self.cache_path, "w", encoding="utf-8") as f:
            json.dump(self.cache, f, ensure_ascii=False, indent=0)
