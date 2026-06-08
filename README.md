# Consolidador de Tabelas de Composição de Alimentos

Pipeline em Python que **baixa, padroniza e funde** várias bases de composição
de alimentos (TACO, USDA FoodData Central, CIQUAL, CoFID, Open Food Facts, etc.)
numa **tabela única**, gerando tanto um **banco SQLite** quanto **arquivos CSV**.

O objetivo é superar a Tabela TACO (597 alimentos) tanto em número de alimentos
quanto em profundidade de nutrientes, mantendo a **rastreabilidade de fonte e
licença** de cada dado.

## ✅ Resultado gerado (já incluído no repositório)

A tabela consolidada já está pronta em **[`tabela_nutricional/`](tabela_nutricional/)**:

| | |
|---|---|
| **Alimentos** | **9.386** (597 TACO + 8.789 USDA) — **15,7×** a TACO |
| **Valores nutricionais** | **278.512** |
| **Nutrientes** | 34 (energia, macros, minerais, vitaminas) |

Arquivo principal: **`tabela_nutricional/tabela_nutricional_completa.csv`**
(1 linha por alimento, colunas de nutriente com nome e unidade em português).
Os **nomes dos alimentos da USDA foram traduzidos para o português**
(coluna `alimento`; o original em inglês fica em `alimento_original`).

### Como os dados foram obtidos (restrição de rede)

Neste ambiente os hosts oficiais (`fdc.nal.usda.gov`, `openfoodfacts.org`,
`ciqual.anses.fr`) **não são acessíveis** pela política de rede — apenas
GitHub/PyPI. Por isso os dados vêm de **espelhos públicos dos mesmos arquivos
originais** no GitHub, e o passo `download` do pipeline é substituído por
`scripts/fetch_sources.sh`:

- **USDA SR Legacy** ← [`maxsu/USDA-SR28`](https://github.com/maxsu/USDA-SR28)
  (arquivos originais SR28/2015, base do "SR Legacy" da FoodData Central),
  convertidos para o formato FoodData Central por `scripts/convert_sr28.py`.
- **TACO 4ª ed.** ← [`machine-learning-mocha/taco`](https://github.com/machine-learning-mocha/taco)
  (CSV dos arquivos oficiais NEPA/UNICAMP).

O **núcleo do algoritmo** (motores `relational`/`wide`, crosswalk, padronização
de unidades, fusão e exportação) roda **sem nenhuma alteração** — só a aquisição
dos dados muda. Onde houver egresso aberto, `python -m src.pipeline download`
baixa direto das fontes oficiais.

**`openfoodfacts` (Brasil) e `usda_foundation`** estão **habilitadas** no
`config.yaml`, mas seus hosts oficiais também estão bloqueados aqui e não têm
espelho no GitHub — então não entram nesta versão da tabela. Ficam prontas para
ingerir onde houver egresso aberto (`python -m src.pipeline download`).

### Tradução dos nomes (USDA EN→PT)

`scripts/translate_usda.py` traduz os nomes da USDA com uma estratégia híbrida:
**glossário do domínio** (substantivos de alimentos, métodos de preparo, cortes,
descritores) com prioridade + **modelo offline** Argos en→pt (via `ctranslate2`)
como fallback; marcas são preservadas. O resultado fica em
`crosswalk/usda_name_pt.csv` (versionado), então a tabela é reproduzível **sem**
baixar o modelo de 70 MB.

### Reproduzir do zero

```bash
pip install -r requirements.txt
bash scripts/fetch_sources.sh                                   # baixa + prepara data/raw/
python -m src.pipeline build  --config config.yaml --only taco,usda_sr_legacy
python -m src.pipeline export --config config.yaml             # -> data/output/csv/
bash scripts/fetch_translation_model.sh                        # modelo en→pt (opcional)
python scripts/translate_usda.py --model en_pt_model           # -> crosswalk/usda_name_pt.csv
python scripts/export_friendly.py                              # -> tabela_nutricional/ (PT-BR)
```

## Como funciona (arquitetura)

Os dados ficam num modelo normalizado em **formato longo** (4 tabelas):

- `sources` — uma linha por base, com a **licença** e o campo `license_free`
  (1 = redistribuível, 0 = exige licença).
- `nutrients` — catálogo canônico de nutrientes, identificados por **tagname
  INFOODS** (ex.: `PROT-`, `FAT`, `ENERC`) com a unidade canônica.
- `foods` — uma linha por alimento **de cada fonte** (não fundimos "arroz da
  TACO" com "arroz da USDA"; cada um é uma linha com sua proveniência).
- `food_nutrients` — os valores por 100 g, ligando alimento → nutriente.

A fusão não depende de um arquivo Python por fonte. Há **dois motores genéricos**
configurados pelo `config.yaml`:

- `relational` — 3 arquivos (alimentos, nutrientes, valores). Ex.: USDA, CNF.
- `wide` — 1 tabela com nutrientes nas colunas. Ex.: TACO, CIQUAL, CoFID,
  Frida, NUTTAB, IBGE, Open Food Facts.

O "idioma comum" da fusão são dois arquivos editáveis em `crosswalk/`:
`nutrients.csv` (catálogo) e `nutrient_crosswalk.csv` (de-para de cada fonte
para os tagnames). **É aqui que você estende a cobertura de nutrientes.**

## Instalação

```bash
python -m venv .venv && source .venv/bin/activate   # opcional
pip install -r requirements.txt
```

## Uso

```bash
# 1. baixa as fontes habilitadas (enabled: true no config.yaml)
python -m src.pipeline download

# 2. carrega + funde tudo no SQLite (data/output/food.db)
python -m src.pipeline build

# 3. gera os CSVs (data/output/csv/)
python -m src.pipeline export

# ou tudo de uma vez:
python -m src.pipeline all
```

Flags úteis:

```bash
--only taco,usda_sr_legacy   # roda só essas fontes
--only-free                  # ignora fontes que exigem licença (license_free=0)
--no-wide                    # não gera o CSV largo (recomendado se incluir o OFF)
```

### Saídas

- `data/output/food.db` — banco SQLite consolidado (consultável via SQL).
- `data/output/csv/`:
  - `food_nutrients_long.csv` — formato longo (1 linha por alimento+nutriente).
  - `food_nutrients_wide.csv` — formato largo (1 linha por alimento, colunas = nutrientes).
  - `foods.csv`, `nutrients.csv`, `sources.csv` — tabelas de apoio.

## Teste rápido (sem internet)

```bash
python tests/make_sample_data.py
python -m src.pipeline build  --config tests/config_sample.yaml
python -m src.pipeline export --config tests/config_sample.yaml
```

Gera dados sintéticos das 3 fontes, funde e exporta — bom para validar o
ambiente antes de baixar os dados reais.

## Fontes e licenças (resumo)

| Fonte | Itens (ordem) | Licença | Redistribuível? | Download |
|---|---|---|---|---|
| USDA SR Legacy | ~7.800 | CC0 | Sim | automático |
| USDA Foundation | ~365 | CC0 | Sim | automático |
| USDA Branded | ~368 mil | CC0 | Sim | automático (grande) |
| CIQUAL (FR) | ~3.500 | CC-BY/Etalab | Sim | manual (Excel) |
| CoFID (UK) | ~3.300 | OGL v3 | Sim | manual (Excel) |
| Frida (DK) | ~1.000 | Atribuição | Sim | manual |
| Canadian Nutrient File | ~6.000 | Gov. aberto | Sim | manual/API |
| NUTTAB (AU) | ~1.500 | FSANZ grátis | Sim | manual |
| Open Food Facts | ~milhões | ODbL (share-alike) | Sim* | automático (~9 GB .gz) |
| TACO | 597 | Citar a fonte | Sim | manual |
| IBGE/POF | ~2.000 | Público | Sim | manual (PDF) |
| **TBCA** | **~5.700** | **CC BY-NC-ND** | **NÃO** | só consulta |
| EuroFIR | agregador | Paga | Não | — |
| Nutritionix | ~1,9 mi | Paga | Não | API |

\* ODbL é *share-alike*: se você modificar a base derivada, deve compartilhar
as melhorias sob a mesma licença. Atenção em produto comercial fechado.

**Apenas o conjunto livre** (USDA + CIQUAL + CoFID + Frida + CNF + NUTTAB +
TACO + IBGE + Open Food Facts) já passa de **centenas de milhares a milhões de
itens**, com um núcleo analítico profundo de ~25–30 mil alimentos — muito acima
dos 597 da TACO em ambos os eixos.

## Como adicionar/ligar uma fonte

1. No `config.yaml`, coloque `enabled: true` e confira `download_url`
   (as URLs do USDA mudam de nome a cada versão — veja
   https://fdc.nal.usda.gov/download-datasets).
2. Para fontes `manual: true` (TACO, CIQUAL, CoFID, IBGE...), baixe o arquivo
   e salve no caminho indicado em `data/raw/`.
3. Abra o arquivo e confira os **cabeçalhos das colunas**; ajuste o
   `nutrient_crosswalk.csv` para mapear cada coluna ao tagname correto.
4. Rode `build` e veja o relatório de "nutrientes SEM de-para" — ele lista o
   que ficou de fora para você completar o crosswalk.

## Avisos importantes (qualidade dos dados)

- **Harmonização**: fatores de conversão de proteína diferem entre fontes
  (N×6,25 vs. fatores de Jones na CIQUAL); energia pode vir em kJ ou kcal
  (convertida automaticamente); valores ausentes ficam como `NULL`, **nunca 0**.
- **Dados de rótulo** (USDA Branded, Open Food Facts) têm precisão limitada
  (a regra da FDA permite ±20%; o OFF é colaborativo, com campos faltando).
- **TBCA**: a mais rica fonte brasileira, mas o `CC BY-NC-ND` **proíbe
  redistribuição/uso comercial**. Fica desligada por padrão. Para uso comercial,
  contate os coordenadores (tbca.contato@usp.br).
- **TACO** é de 2011; valores podem estar desatualizados para produtos
  reformulados.
- Mantenha sempre os **créditos por fonte** ao publicar (todas as fontes livres
  exigem no mínimo atribuição).
