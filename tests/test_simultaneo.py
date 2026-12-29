"""Aceitação: atendimento simultâneo por serviço (specs 001, 002 e 006)."""

from .conftest import DONO, dt


def _colora(amb, contato, nome):
    amb.enviar("coloração quarta às 14h", contato=contato, nome=nome)
    return amb.enviar("sim", contato=contato, nome=nome)


def test_padrao_e_um_por_vez(amb):
    assert all(s.max_simultaneos == 1 for s in amb.config.servicos)
    assert "Prontinho!" in _colora(amb, "5511911111111", "Ana")
    r = amb.enviar("coloração quarta às 14h", contato="5511922222222", nome="Bia")
    assert "14:00 não está disponível" in r


def test_dono_libera_e_duas_clientes_no_mesmo_horario(amb):
    amb.enviar("#simultaneo coloração 2", contato=DONO)
    assert "até 2 clientes" in amb.canal.ultimo_para(DONO)
    assert amb.repo.obter_configuracao().servico("coloracao").max_simultaneos == 2
    assert "Prontinho!" in _colora(amb, "5511911111111", "Ana")
    assert "Prontinho!" in _colora(amb, "5511922222222", "Bia")
    r = amb.enviar("coloração quarta às 14h", contato="5511933333333", nome="Cris")
    assert "14:00 não está disponível" in r
    r = amb.enviar("corte quarta às 15h", contato="5511944444444", nome="Duda")
    assert "15:00 não está disponível" in r
    assert len(amb.cal.eventos) == 2


def test_voltar_para_um(amb):
    amb.enviar("#simultaneo coloracao 2", contato=DONO)
    amb.enviar("#simultaneo coloracao 1", contato=DONO)
    assert "um cliente por vez" in amb.canal.ultimo_para(DONO)
    assert amb.agente.config.servico("coloracao").max_simultaneos == 1


def test_comando_invalido_e_lista(amb):
    amb.enviar("#simultaneo coloracao 50", contato=DONO)
    assert "Use: #simultaneo" in amb.canal.ultimo_para(DONO)
    amb.enviar("#servicos", contato=DONO)
    lista = amb.canal.ultimo_para(DONO)
    assert "Coloração (coloracao): 120 min, um por vez" in lista


def test_bloqueio_manual_impede_mesmo_servico_simultaneo(amb):
    amb.enviar("#simultaneo coloracao 3", contato=DONO)
    amb.cal.adicionar_evento_manual(dt(13, 14), dt(13, 15))
    r = amb.enviar("coloração quarta às 14h")
    assert "14:00 não está disponível" in r
