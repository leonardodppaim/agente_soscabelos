#!/usr/bin/env bash
# SessionStart: instala as dependências nas sessões do Claude Code na nuvem.
set -euo pipefail
[[ "${CLAUDE_CODE_REMOTE:-}" == "true" ]] || exit 0
cd "$CLAUDE_PROJECT_DIR"
pip install --quiet -e ".[dev]" >/dev/null 2>&1 || echo "Aviso: não consegui instalar as dependências." >&2
exit 0
