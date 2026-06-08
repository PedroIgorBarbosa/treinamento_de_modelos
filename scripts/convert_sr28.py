#!/usr/bin/env python3
"""Converte os arquivos ASCII da USDA SR28 para o formato FoodData Central.

A USDA SR28 (Standard Reference, Release 28, 2015) e a base que a USDA
importou como "SR Legacy" no FoodData Central. Os arquivos originais usam
um formato ASCII delimitado por '^' com texto entre '~' (ex.: ~01001~^~0100~).

Este script le os 4 arquivos relevantes e escreve os 3 CSVs no MESMO formato
do FoodData Central que o motor 'relational' do pipeline ja espera
(data/raw/usda_sr_legacy/food.csv, nutrient.csv, food_nutrient.csv). Assim o
algoritmo de consolidacao roda SEM nenhuma alteracao.

Por que existe: neste ambiente o host oficial fdc.nal.usda.gov nao e acessivel
(politica de rede), entao os dados sao obtidos de um espelho publico dos
arquivos originais SR28:

    git clone https://github.com/maxsu/USDA-SR28

Uso:
    python scripts/convert_sr28.py --src /caminho/para/USDA-SR28 \
        --out data/raw/usda_sr_legacy

Mapeamento de colunas (SR28 -> FDC):
    FOOD_DES.txt  -> food.csv         (NDB_No->fdc_id, Long_Desc->description,
                                       FdGrp_Desc->food_category_id)
    NUTR_DEF.txt  -> nutrient.csv     (Nutr_No->id e nutrient_nbr, Units, NutrDesc)
    NUT_DATA.txt  -> food_nutrient.csv(NDB_No->fdc_id, Nutr_No->nutrient_id, Nutr_Val->amount)
    FD_GROUP.txt  -> nomes legiveis dos grupos de alimentos
"""
import argparse
import os

import pandas as pd

# Layout das colunas dos arquivos SR28 (sr28_doc.pdf da USDA).
FOOD_DES_COLS = ["NDB_No", "FdGrp_Cd", "Long_Desc", "Shrt_Desc", "ComName",
                 "ManufacName", "Survey", "Ref_desc", "Refuse", "SciName",
                 "N_Factor", "Pro_Factor", "Fat_Factor", "CHO_Factor"]
NUTR_DEF_COLS = ["Nutr_No", "Units", "Tagname", "NutrDesc", "Num_Dec", "SR_Order"]
NUT_DATA_COLS = ["NDB_No", "Nutr_No", "Nutr_Val", "Num_Data_Pts", "Std_Error",
                 "Src_Cd", "Deriv_Cd", "Ref_NDB_No", "Add_Nutr_Mark", "Num_Studies",
                 "Min", "Max", "DF", "Low_EB", "Up_EB", "Stat_cmt", "AddMod_Date", "CC"]
FD_GROUP_COLS = ["FdGrp_Cd", "FdGrp_Desc"]


def read_sr(path, cols):
    """Le um arquivo SR28 (^ delimitado, ~ qualificador de texto, latin-1)."""
    return pd.read_csv(path, sep="^", quotechar="~", names=cols, dtype=str,
                       header=None, encoding="latin-1",
                       keep_default_na=False, na_values=[""])


def main():
    ap = argparse.ArgumentParser(description="USDA SR28 ASCII -> CSV (formato FDC)")
    ap.add_argument("--src", required=True, help="pasta com FOOD_DES.txt, NUT_DATA.txt, ...")
    ap.add_argument("--out", default="data/raw/usda_sr_legacy", help="pasta de saida")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    food = read_sr(os.path.join(a.src, "FOOD_DES.txt"), FOOD_DES_COLS)
    nutr = read_sr(os.path.join(a.src, "NUTR_DEF.txt"), NUTR_DEF_COLS)
    vals = read_sr(os.path.join(a.src, "NUT_DATA.txt"), NUT_DATA_COLS)
    grp = read_sr(os.path.join(a.src, "FD_GROUP.txt"), FD_GROUP_COLS)

    grp_map = dict(zip(grp["FdGrp_Cd"], grp["FdGrp_Desc"]))

    # food.csv (formato FDC). food_category_id recebe o NOME legivel do grupo.
    food_out = pd.DataFrame({
        "fdc_id": food["NDB_No"],
        "data_type": "analytic",
        "description": food["Long_Desc"],
        "food_category_id": food["FdGrp_Cd"].map(grp_map).fillna(food["FdGrp_Cd"]),
    })
    food_out.to_csv(os.path.join(a.out, "food.csv"), index=False)

    # nutrient.csv: id == nutrient_nbr == Nutr_No (o crosswalk usa o numero).
    nutr_out = pd.DataFrame({
        "id": nutr["Nutr_No"],
        "name": nutr["NutrDesc"],
        "unit_name": nutr["Units"],
        "nutrient_nbr": nutr["Nutr_No"],
    })
    nutr_out.to_csv(os.path.join(a.out, "nutrient.csv"), index=False)

    # food_nutrient.csv (formato FDC).
    val_out = pd.DataFrame({
        "id": range(1, len(vals) + 1),
        "fdc_id": vals["NDB_No"],
        "nutrient_id": vals["Nutr_No"],
        "amount": vals["Nutr_Val"],
    })
    val_out.to_csv(os.path.join(a.out, "food_nutrient.csv"), index=False)

    print(f"OK: {len(food_out)} alimentos, {len(nutr_out)} nutrientes, "
          f"{len(val_out)} valores -> {a.out}")


if __name__ == "__main__":
    main()
