#!/usr/bin/env python3
"""PreToolUse: bloqueia segredos e pede confirmação antes de mexer em specs e na constituição."""

import json
import re
import sys

entrada = json.load(sys.stdin)
caminho = (entrada.get("tool_input") or {}).get("file_path", "")
nome = caminho.rsplit("/", 1)[-1]


def decidir(decisao: str, motivo: str) -> None:
    saida = {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": decisao,
            "permissionDecisionReason": motivo,
        }
    }
    print(json.dumps(saida, ensure_ascii=False))
    sys.exit(0)


segredo = (
    nome == ".env"
    or (nome.endswith(".env") and nome != ".env.exemplo")
    or re.fullmatch(r"(credentials|token).*\.json", nome)
)
if segredo:
    decidir("deny", f"{nome} guarda segredos e não deve ser editado pelo agente (constituição).")

if re.search(r"(^|/)specs/", caminho) or caminho.endswith("docs/sdd/00-constituicao.md"):
    decidir(
        "ask",
        "Mudança em spec ou na constituição precisa de aprovação do Léo (CLAUDE.md).",
    )
