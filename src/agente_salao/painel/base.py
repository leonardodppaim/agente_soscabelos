"""O que as partes do painel têm em comum."""

from __future__ import annotations

import re

from pydantic import BaseModel

from ..agente.textos import normalizar


class ErroPainel(Exception):
    """Mensagem para o dono, com o código HTTP."""

    def __init__(self, mensagem: str, codigo: int = 400) -> None:
        super().__init__(mensagem)
        self.codigo = codigo


class Texto(BaseModel):
    model_config = {"str_strip_whitespace": True}


def novo_id(nome: str, usados: set[str]) -> str:
    base = re.sub(r"[^a-z0-9]+", "_", normalizar(nome)).strip("_") or "item"
    novo, n = base, 2
    while novo in usados:
        novo, n = f"{base}_{n}", n + 1
    return novo
