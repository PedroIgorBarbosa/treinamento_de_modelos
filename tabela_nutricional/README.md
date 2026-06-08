# Tabela Nutricional Consolidada

Saída do pipeline `food-table-builder` consolidando **TACO 4ª ed.** (Brasil) +
**USDA SR Legacy / SR28** (EUA) num único conjunto, com rastreabilidade de
fonte e licença por alimento.

## Números

| | |
|---|---|
| **Alimentos** | **9.386** (597 TACO + 8.789 USDA) |
| **Valores nutricionais** | **278.512** (1 por alimento × nutriente) |
| **Nutrientes** | 34 (energia, macros, minerais, vitaminas) |
| **Referência (TACO sozinha)** | 597 alimentos |

> Cobertura média: ~30 nutrientes/alimento (USDA) e ~23 (TACO).

## Arquivos

- **`tabela_nutricional_completa.csv`** — a tabela principal. 1 linha por
  alimento; colunas de nutriente já com **nome e unidade em português**
  (`Energia (kcal)`, `Proteina (g)`, `Sodio (mg)`...), na ordem nutricional
  usual. As primeiras colunas trazem a proveniência: `fonte`, `pais`,
  `licenca`, `id_na_fonte`, `alimento`, `grupo`.
- **`food_nutrients_long.csv.gz`** — formato longo (1 linha por
  alimento+nutriente), ideal para análise/BI. Colunas: `food_id, source_code,
  food_name, tagname, nutrient, value_per_100g, unit, data_type`.
- **`nutrientes.csv`** — catálogo de nutrientes (tagname INFOODS, nome, unidade).
- **`fontes.csv`** — fontes e **licenças** (use para dar os créditos).

Todos os valores são **por 100 g**. Ausências ficam **vazias** (nunca `0`);
traços (`Tr`) viram `0`. Unidades padronizadas: energia em kcal, massa em
g/mg/µg conforme o nutriente.

## Atribuição (obrigatória)

- **TACO** — Tabela Brasileira de Composição de Alimentos, 4ª ed., NEPA/UNICAMP
  (2011). Reprodução permitida com citação da fonte.
- **USDA** — FoodData Central / National Nutrient Database SR28 (2015), USDA ARS.
  Domínio público (CC0).

## Como regenerar

```bash
bash scripts/fetch_sources.sh
python3 -m src.pipeline build  --config config.yaml --only taco,usda_sr_legacy
python3 -m src.pipeline export --config config.yaml
python3 scripts/export_friendly.py
```
