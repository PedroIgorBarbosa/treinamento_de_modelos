"""Gera dados SINTETICOS no formato de cada fonte para testar o pipeline
de ponta a ponta sem internet. NAO sao dados nutricionais reais.

Tudo e escrito em data/raw/sample/ para NUNCA sobrescrever os dados reais
(TACO/USDA) que ficam diretamente em data/raw/.
"""
import csv
import os

ROOT = os.path.join(os.path.dirname(__file__), "..")
RAW = os.path.join(ROOT, "data", "raw")
SAMPLE = os.path.join(RAW, "sample")


def w(path, header, rows, sep=","):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        wr = csv.writer(f, delimiter=sep)
        wr.writerow(header)
        wr.writerows(rows)


def make_usda():
    d = os.path.join(SAMPLE, "usda_sr_legacy")
    w(os.path.join(d, "food.csv"),
      ["fdc_id", "data_type", "description", "food_category_id"],
      [["1001", "sr_legacy_food", "Rice, white, cooked", "20"],
       ["1002", "sr_legacy_food", "Chicken breast, roasted", "5"]])
    w(os.path.join(d, "nutrient.csv"),
      ["id", "name", "unit_name", "nutrient_nbr"],
      [["1003", "Protein", "G", "203"],
       ["1004", "Total lipid (fat)", "G", "204"],
       ["1008", "Energy", "KCAL", "208"],
       ["1087", "Calcium, Ca", "MG", "301"],
       ["1089", "Iron, Fe", "MG", "303"]])
    w(os.path.join(d, "food_nutrient.csv"),
      ["id", "fdc_id", "nutrient_id", "amount"],
      [["1", "1001", "1008", "130"], ["2", "1001", "1003", "2.7"],
       ["3", "1001", "1004", "0.3"], ["4", "1001", "1087", "10"],
       ["5", "1002", "1008", "165"], ["6", "1002", "1003", "31"],
       ["7", "1002", "1004", "3.6"], ["8", "1002", "1089", "1.0"]])


def make_taco():
    # Mesmos cabecalhos (e sep ';') do CSV real da TACO 4a ed.
    w(os.path.join(SAMPLE, "taco", "taco.csv"),
      ["Número do Alimento", "Categoria do alimento", "Descrição dos alimentos",
       "Energia (kcal)", "Proteína (g)", "Lipídeos (g)", "Carboidrato (g)",
       "Cálcio (mg)", "Ferro (mg)", "Vitamina C (mg)"],
      [["1", "Cereais e derivados", "Arroz, tipo 1, cozido", "128", "2,5", "0,2", "28,1", "4", "0,1", "0"],
       ["2", "Leguminosas", "Feijao carioca, cozido", "76", "4,8", "0,5", "13,6", "27", "1,3", "Tr"]],
      sep=";")


def make_off():
    # TSV pequeno; inclui 1 produto fora do Brasil p/ testar o filtro de pais.
    w(os.path.join(SAMPLE, "off_sample.tsv"),
      ["code", "product_name", "countries_tags",
       "energy-kcal_100g", "proteins_100g", "fat_100g", "carbohydrates_100g",
       "sugars_100g", "salt_100g", "sodium_100g"],
      [["789", "Refrigerante cola", "en:brazil", "42", "0", "0", "10.6", "10.6", "0.01", "0.004"],
       ["790", "Biscoito recheado", "en:brazil,en:france", "480", "6", "20", "68", "35", "0.5", "0.2"],
       ["791", "Some US snack", "en:united-states", "500", "5", "25", "60", "30", "1.0", "0.4"]],
      sep="\t")


if __name__ == "__main__":
    make_usda(); make_taco(); make_off()
    print("Dados de amostra gerados em", SAMPLE)
