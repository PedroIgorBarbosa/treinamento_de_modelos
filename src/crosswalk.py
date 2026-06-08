"""Carrega os arquivos de mapeamento (de-para) que ficam em crosswalk/.

- nutrients.csv          : catalogo canonico  (tagname, name, unit)
- nutrient_crosswalk.csv : de-para            (source_code, source_key, tagname)
- source_registry.csv    : fontes + licencas  (source_code, name, country, license, license_free, url)

O 'source_key' e o identificador do nutriente NAQUELA fonte:
  - fontes relacionais (USDA, CNF): o id ou nome do nutriente
  - fontes "largas" (CIQUAL, TACO, OFF...): o cabecalho da coluna
Use source_code = '*' para um de-para que vale para qualquer fonte.
"""
import csv
import os

CROSSWALK_DIR = os.path.join(os.path.dirname(__file__), "..", "crosswalk")


def _read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def load_nutrients():
    """tagname -> {'name':..., 'unit':...}"""
    rows = _read_csv(os.path.join(CROSSWALK_DIR, "nutrients.csv"))
    return {r["tagname"]: {"name": r["name"], "unit": r["unit"]} for r in rows}


def load_crosswalk():
    """(source_code, source_key_lower) -> tagname, com fallback '*'."""
    rows = _read_csv(os.path.join(CROSSWALK_DIR, "nutrient_crosswalk.csv"))
    table = {}
    for r in rows:
        sc = (r.get("source_code") or "").strip()
        sk = r.get("source_key")
        tag = r.get("tagname")
        if not sc or sc.startswith("#") or sk is None or tag is None:
            continue  # ignora comentarios e linhas incompletas
        table[(sc, sk.strip().lower())] = tag.strip()
    return table


def resolve_tagname(crosswalk, source_code, source_key):
    """Procura o tagname para (fonte, chave); cai para o curinga '*'."""
    if source_key is None:
        return None
    k = str(source_key).strip().lower()
    return crosswalk.get((source_code, k)) or crosswalk.get(("*", k))


def load_sources():
    rows = _read_csv(os.path.join(CROSSWALK_DIR, "source_registry.csv"))
    for r in rows:
        r["license_free"] = 1 if str(r.get("license_free", "0")).strip() in {"1", "true", "True"} else 0
    return rows
