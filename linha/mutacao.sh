#!/bin/sh
# Altera as travas da linha uma a uma. Uma alteração que nenhum teste percebe é um teste que falta.
# Trabalha em uma cópia, porque a ferramenta grava ao lado do código.
cd "$(dirname "$0")/.." || exit 2
copy=$(mktemp -d)
trap 'rm -rf "$copy"' EXIT
cp -r linha pedidos pyproject.toml "$copy" && cd "$copy" || exit 2
mutmut run >mutacao.log 2>&1 || { tail -40 mutacao.log; exit 1; }
left=$(mutmut results)
[ -z "$left" ] && echo "Todas as alterações foram percebidas." && exit 0
echo "Alterações que nenhum teste percebeu:"
echo "$left" | cut -d: -f1 | while read -r mutant; do mutmut show "$mutant" | grep -E '^(#|[-+] )'; done
exit 1
