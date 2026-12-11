#!/usr/bin/env bash
# Ollama varsayılan bağlamı (4096 token) bu ajan için YETERSİZ: sistem istemi + 7 araç
# şeması tek başına ~2.5K token. Bağlam dolunca Ollama konuşmanın başını (sistem istemi ve
# araç tanımları dahil) sessizce keser → model döngüye girer, araç uydurur, çok yavaşlar.
# Bu betik 16K bağlamlı takma adlar oluşturur:  auditor-4b, auditor-8b
set -euo pipefail
CTX=${CTX:-16384}
tmp=$(mktemp)
for pair in "auditor-4b:qwen3:4b-instruct-2507-q4_K_M" "auditor-8b:qwen3:8b"; do
  alias=${pair%%:*}; base=${pair#*:}
  ollama pull "$base"
  printf 'FROM %s\nPARAMETER num_ctx %s\n' "$base" "$CTX" > "$tmp"
  ollama create "$alias" -f "$tmp"
  echo "✓ $alias ← $base (num_ctx=$CTX)"
done
rm -f "$tmp"
