#!/usr/bin/env python3
"""Gera uma tabela nutricional "larga" e legivel (cabecalhos em portugues).

A exportacao padrao do pipeline (food_nutrients_wide.csv) usa os tagnames
INFOODS como cabecalho (ENERC, CHOCDF, PROT-...). Este script le o banco
consolidado (data/output/food.db) e produz uma planilha amigavel:

  - 1 linha por alimento (de cada fonte, com proveniencia e licenca);
  - nome do alimento em PORTUGUES (coluna 'alimento') + o original na lingua
    da fonte ('alimento_original'). Os nomes da USDA (ingles) sao traduzidos
    pelo cache crosswalk/usda_name_pt.csv (veja scripts/translate_usda.py);
  - grupos da USDA tambem traduzidos (GROUP_PT);
  - colunas de nutriente com NOME + UNIDADE (ex.: "Energia (kcal)"), na ordem
    nutricional canonica definida em crosswalk/nutrients.csv;
  - colunas sem nenhum dado sao omitidas.

Uso:
  python scripts/export_friendly.py \
      --db data/output/food.db \
      --order crosswalk/nutrients.csv \
      --pt crosswalk/usda_name_pt.csv \
      --out tabela_nutricional/tabela_nutricional_completa.csv
"""
import argparse
import csv
import os
import sqlite3
import sys

import pandas as pd

# GROUP_PT (traducao dos 25 grupos da USDA) vem do tradutor, evitando duplicar.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from translate_usda import GROUP_PT
except Exception:
    GROUP_PT = {}


def nutrient_order(order_csv):
    """Ordem canonica dos tagnames, conforme o catalogo."""
    with open(order_csv, encoding="utf-8-sig", newline="") as f:
        return [r["tagname"] for r in csv.DictReader(f)]


def load_pt(path):
    """source_food_id -> nome em portugues (cache de traducao da USDA)."""
    if not path or not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8", newline="") as f:
        return {r["source_food_id"]: r["name_pt"] for r in csv.DictReader(f)
                if r.get("name_pt")}


def main():
    ap = argparse.ArgumentParser(description="Tabela nutricional larga e legivel")
    ap.add_argument("--db", default="data/output/food.db")
    ap.add_argument("--order", default="crosswalk/nutrients.csv")
    ap.add_argument("--pt", default="crosswalk/usda_name_pt.csv")
    ap.add_argument("--out", default="tabela_nutricional/tabela_nutricional_completa.csv")
    a = ap.parse_args()
    os.makedirs(os.path.dirname(a.out), exist_ok=True)

    conn = sqlite3.connect(a.db)

    nutr = pd.read_sql_query("SELECT tagname, name, unit FROM nutrients", conn)
    label = {r.tagname: f"{r.name} ({r.unit})" for r in nutr.itertuples()}

    foods = pd.read_sql_query(
        """SELECT f.food_id, f.source_code, s.name AS fonte, s.country AS pais,
                  s.license AS licenca, f.source_food_id AS id_na_fonte,
                  f.food_name AS alimento_original, f.food_group AS grupo
           FROM foods f JOIN sources s ON s.source_code = f.source_code""", conn)

    long_df = pd.read_sql_query(
        "SELECT food_id, tagname, value_per_100g FROM food_nutrients", conn)
    conn.close()

    # Nome em portugues: USDA via cache; demais fontes ja vem em PT (mantem original).
    pt = load_pt(a.pt)
    is_usda = foods["source_code"].str.startswith("usda")
    foods["alimento"] = foods["alimento_original"]
    foods.loc[is_usda, "alimento"] = (
        foods.loc[is_usda, "id_na_fonte"].map(pt)
        .fillna(foods.loc[is_usda, "alimento_original"]))
    # Grupos da USDA -> PT (TACO ja esta em PT, nao casa no dict e fica igual).
    foods["grupo"] = foods["grupo"].map(lambda g: GROUP_PT.get(g, g))

    pivot = long_df.pivot_table(index="food_id", columns="tagname",
                                values="value_per_100g", aggfunc="first")

    # Ordem canonica; mantem so o que existe no catalogo E tem ao menos 1 valor.
    cols = [t for t in nutrient_order(a.order) if t in pivot.columns
            and pivot[t].notna().any()]
    pivot = pivot[cols].rename(columns=label)

    meta = ["fonte", "pais", "licenca", "id_na_fonte", "alimento",
            "alimento_original", "grupo"]
    out = (foods[["food_id"] + meta].merge(pivot, on="food_id", how="left")
           .drop(columns=["food_id"]))
    out.to_csv(a.out, index=False, encoding="utf-8")
    n_pt = int(is_usda.sum())
    print(f"OK: {len(out)} alimentos x {len(cols)} nutrientes -> {a.out} "
          f"({n_pt} nomes USDA traduzidos)")


if __name__ == "__main__":
    main()
