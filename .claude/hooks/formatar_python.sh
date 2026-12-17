#!/usr/bin/env bash
# PostToolUse: formata e corrige o lint do arquivo .py que acabou de ser editado.
caminho="$(python3 -c 'import json,sys; print((json.load(sys.stdin).get("tool_input") or {}).get("file_path",""))')"
[[ "$caminho" == *.py && -f "$caminho" ]] || exit 0
command -v ruff >/dev/null 2>&1 || exit 0
ruff format --quiet "$caminho"
if ! saida="$(ruff check --fix --quiet "$caminho" 2>&1)"; then
  echo "ruff encontrou problemas que não corrigiu sozinho em $caminho:" >&2
  echo "$saida" >&2
  exit 2
fi
exit 0
