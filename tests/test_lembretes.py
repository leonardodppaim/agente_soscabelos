"""Testes de aceitação da spec 005 — Lembretes."""

from agente_salao.lembretes import enviar_lembretes

from .conftest import CLIENTE, dt


def _marcado(amb):
    amb.enviar("corte amanhã às 10h")
    amb.enviar("sim")
    return next(iter(amb.cal.eventos.values()))


def test_envia_24h_antes_uma_vez(amb):
    ev = _marcado(amb)
    amb.relogio.momento = dt(12, 9, 30)  # 24h30 antes: dentro da janela de 23 a 25 horas
    assert enviar_lembretes(amb.agente, "lembrete_agendamento") == 1
    contato, nome, params = amb.canal.modelos[0]
    assert contato == CLIENTE and nome == "lembrete_agendamento"
    assert params == ["Maria Souza", "Corte", "quarta-feira, 13 de janeiro", "10:00"]
    assert amb.cal.eventos[ev.id_evento].lembrete_enviado
    assert enviar_lembretes(amb.agente, "lembrete_agendamento") == 0


def test_fora_da_janela_nao_envia(amb):
    _marcado(amb)
    amb.relogio.momento = dt(12, 7)  # 27 h antes
    assert enviar_lembretes(amb.agente, "x") == 0


def test_evento_manual_sem_cliente_nao_recebe(amb):
    amb.cal.adicionar_evento_manual(dt(13, 10), dt(13, 11), "Cliente de balcão")
    amb.relogio.momento = dt(12, 10)
    assert enviar_lembretes(amb.agente, "x") == 0


def test_resposta_sim_confirma(amb):
    ev = _marcado(amb)
    amb.relogio.momento = dt(12, 10)
    enviar_lembretes(amb.agente, "x")
    r = amb.enviar("sim, vou")
    assert "Obrigado por confirmar" in r
    assert amb.cal.eventos[ev.id_evento].status == "confirmado_cliente"


def test_resposta_nao_oferece_remarcar_ou_cancelar(amb):
    ev = _marcado(amb)
    amb.relogio.momento = dt(12, 10)
    enviar_lembretes(amb.agente, "x")
    r = amb.enviar("não")
    assert "REMARCAR ou CANCELAR" in r
    r = amb.enviar("cancelar")
    assert "Quer mesmo cancelar" in r
    amb.enviar("sim")
    assert ev.id_evento not in amb.cal.eventos


def test_resposta_ao_lembrete_vale_depois_de_2_horas(amb):
    amb.enviar("corte amanhã às 10h")
    amb.enviar("sim")
    assert enviar_lembretes(amb.agente, "lembrete_agendamento") == 1
    amb.relogio.momento = dt(12, 18)
    assert "Obrigado por confirmar" in amb.enviar("sim")
