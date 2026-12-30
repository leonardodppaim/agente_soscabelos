"""O que as partes do painel têm em comum."""

from __future__ import annotations

import re

from pydantic import BaseModel

from ..agente.textos import normalizar
from ..exclusao import normalizar_telefone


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


def telefone_valido(texto: str) -> str:
    tel = normalizar_telefone(texto)
    if not re.fullmatch(r"55\d{10,11}", tel):
        raise ErroPainel("Confira o telefone: use DDD e número, como 11 99999-9999.")
    return tel
