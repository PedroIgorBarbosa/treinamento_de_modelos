#!/usr/bin/env bash
# Baixa o modelo de traducao OFFLINE en->pt (Argos, via espelho no GitHub) e o
# descompacta em ./en_pt_model/. Necessario SO para RE-gerar a traducao
# (crosswalk/usda_name_pt.csv); a tabela final ja vem traduzida no repositorio.
#
# O host oficial do Argos (argos-net.com) esta bloqueado neste ambiente; por
# isso usamos o .argosmodel commitado em github.com/bruno-viva/argos.
set -euo pipefail
cd "$(dirname "$0")/.."

TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
git clone --filter=blob:none --no-checkout --depth 1 -q \
    https://github.com/bruno-viva/argos.git "$TMP/argos"
(cd "$TMP/argos" && git checkout HEAD -- translate-en_pt-1_1.argosmodel)
rm -rf en_pt_model && mkdir -p en_pt_model
unzip -q "$TMP/argos/translate-en_pt-1_1.argosmodel" -d en_pt_model

echo "OK: modelo en->pt em ./en_pt_model"
echo "Agora:  pip install ctranslate2 sentencepiece"
echo "        python3 scripts/translate_usda.py --model en_pt_model"
