# Tabela Nutricional Consolidada

Saída do pipeline `food-table-builder` consolidando **TACO 4ª ed.** (Brasil) +
**USDA SR Legacy / SR28** (EUA) num único conjunto, com **nomes em português** e
rastreabilidade de fonte e licença por alimento.

## Números

| | |
|---|---|
| **Alimentos** | **9.386** (597 TACO + 8.789 USDA) |
| **Valores nutricionais** | **278.512** (1 por alimento × nutriente) |
| **Nutrientes** | 34 (energia, macros, minerais, vitaminas) |
| **Nomes traduzidos (USDA EN→PT)** | 8.789 |
| **Referência (TACO sozinha)** | 597 alimentos |

## Arquivos

- **`tabela_nutricional_completa.csv`** — a tabela principal. 1 linha por
  alimento. Colunas iniciais de proveniência:
  `fonte, pais, licenca, id_na_fonte, alimento, alimento_original, grupo`,
  seguidas dos nutrientes com **nome e unidade em português**
  (`Energia (kcal)`, `Proteina (g)`, `Sodio (mg)`...).
  - `alimento` — nome em **português** (USDA traduzido; TACO no original PT).
  - `alimento_original` — nome na língua da fonte (inglês na USDA), para conferência.
  - `grupo` — grupo do alimento (os 25 grupos da USDA também traduzidos).
- **`food_nutrients_long.csv.gz`** — formato longo (1 linha por
  alimento+nutriente), ideal para análise/BI. Usa o nome **original** da fonte.
- **`nutrientes.csv`** — catálogo de nutrientes (tagname INFOODS, nome, unidade).
- **`fontes.csv`** — fontes e **licenças** (use para dar os créditos).

Todos os valores são **por 100 g**. Ausências ficam **vazias** (nunca `0`);
traços (`Tr`) viram `0`. Unidades padronizadas: energia em kcal, massa em
g/mg/µg conforme o nutriente.

## Tradução dos nomes (USDA EN→PT)

A USDA descreve alimentos num vocabulário controlado e telegráfico
("Beef, ground, raw"). A tradução é **híbrida** (`scripts/translate_usda.py`):
um glossário do domínio (substantivos de alimentos, métodos de preparo,
descritores, cortes) com **prioridade**, e um modelo de tradução **offline**
(Argos en→pt via ctranslate2) como fallback. Marcas (KELLOGG'S, McDONALD'S…)
são preservadas. Resultado fica em `crosswalk/usda_name_pt.csv` (versionado),
então a tabela é reproduzível **sem** baixar o modelo de 70 MB.

> É tradução automática de ~8,8 mil itens: ótima na maioria, com pequenas
> imperfeições residuais (ordem de palavras/gênero) em casos raros. O
> `alimento_original` permite sempre conferir.

## Outras fontes

`openfoodfacts` (produtos do Brasil) e `usda_foundation` estão **habilitadas**
no `config.yaml`, mas seus hosts oficiais estão **bloqueados** neste ambiente e
não têm espelho no GitHub — então não entram nesta versão da tabela. Com egresso
de rede aberto, basta `python -m src.pipeline download && build && export`.

## Atribuição (obrigatória)

- **TACO** — Tabela Brasileira de Composição de Alimentos, 4ª ed., NEPA/UNICAMP
  (2011). Reprodução permitida com citação da fonte.
- **USDA** — FoodData Central / National Nutrient Database SR28 (2015), USDA ARS.
  Domínio público (CC0).

## Como regenerar

```bash
bash scripts/fetch_sources.sh                                  # TACO + USDA SR
python3 -m src.pipeline build  --config config.yaml --only taco,usda_sr_legacy
python3 -m src.pipeline export --config config.yaml
bash scripts/fetch_translation_model.sh                        # modelo en→pt (opcional)
python3 scripts/translate_usda.py --model en_pt_model          # -> crosswalk/usda_name_pt.csv
python3 scripts/export_friendly.py                             # -> esta pasta (PT)
```
