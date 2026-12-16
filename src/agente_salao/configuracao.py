"""Módulo 001 — Configuração do salão: carga e validação do arquivo YAML."""

from __future__ import annotations

import sys
from pathlib import Path

import yaml
from pydantic import ValidationError

from .dominio import ConfiguracaoSalao


class ConfiguracaoInvalida(Exception):
    pass


def ler_configuracao(caminho: str | Path, telefone_dono: str = "") -> ConfiguracaoSalao:
    try:
        dados = yaml.safe_load(Path(caminho).read_text(encoding="utf-8")) or {}
    except FileNotFoundError as e:
        raise ConfiguracaoInvalida(f"arquivo não encontrado: {caminho}") from e
    if telefone_dono:
        dados["telefone_dono"] = telefone_dono
    try:
        return ConfiguracaoSalao.model_validate(dados)
    except ValidationError as e:
        erros = "; ".join(
            f"{'.'.join(str(p) for p in err['loc'])}: {err['msg']}" for err in e.errors()
        )
        raise ConfiguracaoInvalida(f"configuração inválida: {erros}") from e


def main(argv: list[str] | None = None) -> int:
    """Uso: python -m agente_salao.configuracao carregar config/salao.yaml"""
    from .armazenamento import criar_repositorio
    from .configuracoes import obter_configuracoes

    argv = argv if argv is not None else sys.argv[1:]
    if len(argv) != 2 or argv[0] != "carregar":
        print(main.__doc__)
        return 2
    cfg = obter_configuracoes()
    try:
        config = ler_configuracao(argv[1], cfg.telefone_dono)
    except ConfiguracaoInvalida as e:
        print(f"Erro: {e}")
        return 1
    criar_repositorio(cfg).salvar_configuracao(config)
    print(f"Configuração de '{config.nome}' carregada com {len(config.servicos)} serviço(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
