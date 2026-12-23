#!/bin/bash
# Esculpe o mundo (sem argumento) ou só uma faixa: bash mundos/hera/esculpir.sh faixa <nome>   (lê faixas/<nome>.json)
cd "$(dirname "$0")"; M="$(node ../../configuracao.mjs malhas hera)" || exit 2; mkdir -p "$M"; if [ "$1" = faixa ]; then exec node esculpir.mjs faixa "$2"; fi
node esculpir.mjs medidas || exit 1; s=0; for p in pele didymos retalhos pedras; do node esculpir.mjs $p & done; for j in $(jobs -p); do wait $j || s=1; done; exit $s
