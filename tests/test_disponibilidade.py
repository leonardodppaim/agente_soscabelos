from datetime import date

from agente_salao.configuracao import ler_configuracao
from agente_salao.disponibilidade import Ocupacao, cabe, horarios_livres

from .conftest import EXEMPLO, dt

CONFIG = ler_configuracao(EXEMPLO)
CORTE = CONFIG.servico("corte")  # 45 min


def test_respeita_funcionamento_intervalo_e_duracao():
    livres = horarios_livres(CONFIG, CORTE, [], date(2027, 1, 13), dt(12, 10))
    assert livres[0] == dt(13, 9)
    assert livres[1] == dt(13, 9, 15)
    assert dt(13, 11, 15) in livres and dt(13, 11, 30) not in livres  # 11:30+45 > 12:00
    assert dt(13, 12) not in livres  # almoço
    assert livres[-1] == dt(13, 18, 15)


def test_antecedencia_minima_de_uma_hora():
    livres = horarios_livres(CONFIG, CORTE, [], date(2027, 1, 12), dt(12, 10))
    assert livres[0] == dt(12, 11)


def test_evento_na_agenda_ocupa_o_periodo():
    ocupados = [Ocupacao(dt(13, 9, 30), dt(13, 10, 30))]
    livres = horarios_livres(CONFIG, CORTE, ocupados, date(2027, 1, 13), dt(12, 10))
    assert dt(13, 9) not in livres  # 9:00–9:45 conflita
    assert dt(13, 9, 45) not in livres
    assert dt(13, 10, 30) in livres


def test_salao_fechado_nao_oferece_nada():
    assert horarios_livres(CONFIG, CORTE, [], date(2027, 1, 11), dt(10, 10)) == []


def test_horizonte_maximo():
    assert horarios_livres(CONFIG, CORTE, [], date(2027, 3, 2), dt(12, 10)) == []


# --- atendimento simultâneo ---------------------------------------------------


def test_servico_simultaneo_aceita_ate_o_limite():
    um = [Ocupacao(dt(13, 14), dt(13, 16), limite=2)]
    assert cabe(dt(13, 14), dt(13, 16), 2, um)
    dois = um + [Ocupacao(dt(13, 15), dt(13, 17), limite=2)]
    assert not cabe(dt(13, 15), dt(13, 16), 2, dois)
    assert cabe(dt(13, 16), dt(13, 18), 2, dois)  # às 16h só sobra um


def test_servico_exclusivo_nao_entra_em_simultaneo():
    colora = [Ocupacao(dt(13, 14), dt(13, 16), limite=2)]
    assert not cabe(dt(13, 14, 30), dt(13, 15, 15), 1, colora)


def test_evento_manual_e_sempre_exclusivo():
    manual = [Ocupacao(dt(13, 14), dt(13, 15), limite=1)]
    assert not cabe(dt(13, 14), dt(13, 16), 3, manual)


def test_menor_limite_entre_os_sobrepostos_vale():
    ocup = [Ocupacao(dt(13, 14), dt(13, 16), limite=3), Ocupacao(dt(13, 14), dt(13, 16), limite=2)]
    assert not cabe(dt(13, 14), dt(13, 15), 3, ocup)
