from datetime import date

import pytest

from agente_salao.configuracao import ConfiguracaoInvalida, ler_configuracao

from .conftest import EXEMPLO


def test_carrega_exemplo():
    config = ler_configuracao(EXEMPLO)
    assert config.servico("corte").duracao_min == 45
    assert len(config.servicos) == 3


def test_salao_fechado_na_segunda_nao_tem_faixas():
    config = ler_configuracao(EXEMPLO)
    assert config.faixas(date(2027, 1, 11)) == []  # segunda
    assert len(config.faixas(date(2027, 1, 12))) == 2  # terça


def test_servico_sem_duracao_e_recusado(tmp_path):
    arq = tmp_path / "salao.yaml"
    arq.write_text(
        "nome: X\nservicos:\n  - id: corte\n    nome: Corte\n"
        "horario_funcionamento:\n  terca: [{inicio: '09:00', fim: '12:00'}]\n",
        encoding="utf-8",
    )
    with pytest.raises(ConfiguracaoInvalida, match="duracao_min"):
        ler_configuracao(arq)


def test_dia_invalido_e_recusado(tmp_path):
    arq = tmp_path / "salao.yaml"
    arq.write_text(
        "nome: X\nservicos:\n  - {id: c, nome: C, duracao_min: 30}\n"
        "horario_funcionamento:\n  feriado: [{inicio: '09:00', fim: '12:00'}]\n",
        encoding="utf-8",
    )
    with pytest.raises(ConfiguracaoInvalida, match="dias inválidos"):
        ler_configuracao(arq)


def test_faixa_com_fim_antes_do_inicio_e_recusada(tmp_path):
    arq = tmp_path / "salao.yaml"
    arq.write_text(
        "nome: X\nservicos:\n  - {id: c, nome: C, duracao_min: 30}\n"
        "horario_funcionamento:\n  terca: [{inicio: '12:00', fim: '09:00'}]\n",
        encoding="utf-8",
    )
    with pytest.raises(ConfiguracaoInvalida):
        ler_configuracao(arq)
