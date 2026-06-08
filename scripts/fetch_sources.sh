#!/usr/bin/env bash
# Obtem os dados brutos das fontes a partir de espelhos PUBLICOS no GitHub e os
# coloca em data/raw/ no formato que o pipeline espera.
#
# Por que: neste ambiente os hosts oficiais (fdc.nal.usda.gov, openfoodfacts.org,
# ciqual.anses.fr) nao sao acessiveis pela politica de rede. O GitHub e. Entao
# usamos espelhos publicos dos MESMOS arquivos originais:
#   - USDA SR28 (base do "SR Legacy" da FoodData Central): maxsu/USDA-SR28
#   - TACO 4a ed. (NEPA/UNICAMP):                           machine-learning-mocha/taco
#
# Uso:  bash scripts/fetch_sources.sh
set -euo pipefail
cd "$(dirname "$0")/.."

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

echo "== 1/2 USDA SR28 =="
git clone --depth 1 -q https://github.com/maxsu/USDA-SR28.git "$TMP/sr28"
python3 scripts/convert_sr28.py --src "$TMP/sr28" --out data/raw/usda_sr_legacy

echo "== 2/2 TACO 4a ed. =="
git clone --depth 1 -q https://github.com/machine-learning-mocha/taco.git "$TMP/taco"
mkdir -p data/raw/taco
cp "$TMP/taco/tabelas/alimentos.csv" data/raw/taco/taco.csv
echo "OK: data/raw/taco/taco.csv"

echo ""
echo "Pronto. Agora rode:"
echo "  python3 -m src.pipeline build  --config config.yaml --only taco,usda_sr_legacy"
echo "  python3 -m src.pipeline export --config config.yaml"
echo "  python3 scripts/export_friendly.py"
