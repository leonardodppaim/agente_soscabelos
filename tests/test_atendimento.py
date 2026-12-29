"""Testes de aceitação da spec 006 — Atendimento humano."""

from .conftest import CLIENTE, DONO, dt


def test_cliente_pede_pessoa_e_dono_e_avisado(amb):
    r = amb.enviar("quero falar com uma pessoa")
    assert "responsável" in r
    assert amb.conversa().estado == "com_humano"
    aviso = amb.canal.ultimo_para(DONO)
    assert CLIENTE in aviso and "#responder" in aviso


def test_com_humano_agente_fica_quieto_e_repassa_ao_dono(amb):
    amb.enviar("falar com atendente")
    antes = len(amb.canal.textos_para(CLIENTE))
    amb.enviar("quero corte amanhã")
    assert len(amb.canal.textos_para(CLIENTE)) == antes
    assert "quero corte amanhã" in amb.canal.ultimo_para(DONO)


def test_dono_responde_e_devolve(amb):
    amb.enviar("falar com atendente")
    amb.enviar(f"#responder {CLIENTE}: Oi Maria, tudo bem?", contato=DONO)
    assert amb.canal.ultimo_para(CLIENTE) == "Oi Maria, tudo bem?"
    amb.enviar(f"#devolver {CLIENTE}", contato=DONO)
    assert amb.conversa().estado == "livre"
    r = amb.enviar("oi")
    assert "Olá, Maria!" in r


def test_dono_assume(amb):
    amb.enviar(f"#assumir {CLIENTE}", contato=DONO)
    assert amb.conversa().estado == "com_humano"


def test_volta_ao_agente_depois_de_12_horas(amb):
    amb.enviar("falar com atendente")
    amb.relogio.momento = dt(13, 0)
    r = amb.enviar("oi")
    assert "Olá, Maria!" in r


def test_ajuda_e_agenda(amb):
    amb.enviar("#ajuda", contato=DONO)
    assert "#devolver" in amb.canal.ultimo_para(DONO)
    amb.cal.adicionar_evento_manual(dt(12, 15), dt(12, 16), "Escova — Ana")
    amb.enviar("#agenda", contato=DONO)
    agenda = amb.canal.ultimo_para(DONO)
    assert "15:00–16:00 Escova — Ana" in agenda


def test_comando_desconhecido(amb):
    amb.enviar("#xpto", contato=DONO)
    assert "não reconhecido" in amb.canal.ultimo_para(DONO)
