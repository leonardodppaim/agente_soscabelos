"""Testes de aceitação da spec 010 — Nome da cliente."""

import json

import httpx

from agente_salao.agente.interpretador import GeminiInterpretador

from .conftest import CLIENTE, DONO, dt

NOVA = "5511977776666"


def _ate_o_nome(amb, perfil="Ju 💕"):
    amb.enviar("corte amanhã às 10h", contato=NOVA, nome=perfil, nova=True)
    return amb.conversa(NOVA)


def test_cliente_nova_e_perguntada_antes_da_confirmacao(amb):
    amb.enviar("quero um corte amanhã à tarde", contato=NOVA, nome="Ju 💕", nova=True)
    r = amb.enviar("1", contato=NOVA, nome="Ju 💕", nova=True)
    assert "como você se chama" in r
    assert amb.conversa(NOVA).estado == "pedindo_nome"
    assert amb.cal.eventos == {}


def test_nome_informado_vai_para_o_evento(amb):
    _ate_o_nome(amb)
    r = amb.enviar("meu nome é Juliana Alves", contato=NOVA, nome="Ju 💕", nova=True)
    assert r.startswith("Obrigado, Juliana Alves! Posso marcar Corte")
    assert amb.repo.obter_nome_cliente(NOVA) == "Juliana Alves"
    assert amb.cal.eventos == {}
    r = amb.enviar("sim", contato=NOVA, nome="Ju 💕", nova=True)
    assert "Prontinho!" in r
    [ev] = amb.cal.eventos.values()
    assert ev.nome_cliente == "Juliana Alves" and ev.inicio == dt(13, 10)


def test_formas_de_dizer_o_nome(amb):
    for resposta, esperado in [
        ("Ana", "Ana"),
        ("sou a ana paula", "Ana Paula"),
        ("Oi, me chamo Júlia!", "Júlia"),
    ]:
        amb.repo.clientes.pop(NOVA, None)
        amb.repo.conversas.pop(NOVA, None)
        _ate_o_nome(amb)
        amb.enviar(resposta, contato=NOVA, nova=True)
        assert amb.repo.obter_nome_cliente(NOVA) == esperado


def test_cliente_com_nome_guardado_nao_e_perguntada(amb):
    amb.repo.salvar_nome_cliente(NOVA, "Juliana")
    r = amb.enviar("corte amanhã às 10h", contato=NOVA, nome="Ju 💕", nova=True)
    assert "Posso marcar Corte" in r
    amb.enviar("sim", contato=NOVA, nova=True)
    [ev] = amb.cal.eventos.values()
    assert ev.nome_cliente == "Juliana"


def test_resposta_que_nao_e_nome_pergunta_de_novo_e_depois_segue(amb):
    _ate_o_nome(amb)
    r = amb.enviar("pode ser às 15h", contato=NOVA, nome="Ju 💕", nova=True)
    assert "Não entendi o nome" in r
    r = amb.enviar("???", contato=NOVA, nome="Ju 💕", nova=True)
    assert "vou usar o nome Ju 💕" in r and "Posso marcar Corte" in r
    assert amb.repo.obter_nome_cliente(NOVA) is None
    amb.enviar("sim", contato=NOVA, nome="Ju 💕", nova=True)
    [ev] = amb.cal.eventos.values()
    assert ev.nome_cliente == "Ju 💕"


def test_desistir_na_pergunta_do_nome_nao_marca(amb):
    _ate_o_nome(amb)
    r = amb.enviar("desisto", contato=NOVA, nova=True)
    assert "não marquei nada" in r
    assert amb.conversa(NOVA).estado == "livre" and amb.cal.eventos == {}


def test_pedir_pessoa_na_pergunta_do_nome_passa_para_humano(amb):
    _ate_o_nome(amb)
    amb.enviar("quero falar com uma pessoa", contato=NOVA, nova=True)
    assert amb.conversa(NOVA).estado == "com_humano"
    assert "passou para você" in amb.canal.ultimo_para(DONO)


def test_nome_nao_vai_para_o_modelo(amb):
    enviados = []

    def tratar(req):
        enviados.append(req.content.decode())
        resposta = {"intencao": "marcar", "servico": "corte", "data": "2027-01-13"}
        resposta |= {"hora": "10:00", "confianca": 0.9}
        return httpx.Response(
            200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(resposta)}]}}]}
        )

    amb.agente.interp = GeminiInterpretador(
        "chave", "modelo", cliente=httpx.Client(transport=httpx.MockTransport(tratar))
    )
    amb.enviar("corte amanhã às 10h", contato=NOVA, nome="", nova=True)
    assert len(enviados) == 1
    amb.enviar("Rosângela Pereira", contato=NOVA, nome="", nova=True)
    assert len(enviados) == 1, "a resposta com o nome não pode ir ao modelo"
    assert all("Rosângela" not in e and "Pereira" not in e for e in enviados)


def test_remarcar_cancelar_e_consultar_nao_perguntam_nome(amb):
    amb.enviar("corte amanhã às 10h")
    amb.enviar("sim")
    amb.repo.clientes.clear()  # cliente antiga, de antes desta mudança
    assert "Seus horários" in amb.enviar("meus horários", nova=True)
    r = amb.enviar("quero remarcar para quinta às 10h", nova=True)
    assert "Posso remarcar" in r
    amb.enviar("não", nova=True)
    assert "Quer mesmo cancelar" in amb.enviar("quero cancelar", nova=True)
    assert amb.repo.obter_nome_cliente(CLIENTE) is None


def test_marcar_pelo_dono_guarda_o_nome(amb):
    amb.enviar(f"#marcar {NOVA} Beatriz Lima: corte amanhã às 10h", contato=DONO)
    assert amb.repo.obter_nome_cliente(NOVA) == "Beatriz Lima"
    assert "Posso marcar Corte para Beatriz Lima" in amb.canal.ultimo_para(DONO)
