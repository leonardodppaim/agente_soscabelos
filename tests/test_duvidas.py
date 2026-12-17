"""Testes de aceitação da spec 011 — Dúvidas sobre serviços."""

import json

import httpx

from agente_salao.agente.interpretador import Contexto, GeminiInterpretador

from .conftest import DONO, dt


def test_duvida_sobre_servico_cadastrado(amb):
    r = amb.enviar("como funciona o corte? quanto custa?")
    assert "Corte: corte feminino ou masculino" in r
    assert "Duração: cerca de 45 min" in r and "Valor: R$ 50,00" in r
    assert "Quer marcar?" in r
    assert amb.conversa().estado == "livre"


def test_valor_a_partir_de_e_observacoes(amb):
    r = amb.enviar("quanto custa a escova?")
    assert "Valor: a partir de R$ 60,00" in r
    assert "varia com o comprimento" in r


def test_servico_sem_valor_fica_sob_consulta(amb):
    corte = amb.config.servico("corte").model_copy(update={"preco": None})
    servicos = [corte if s.id == "corte" else s for s in amb.config.servicos]
    amb.agente.config = amb.config.model_copy(update={"servicos": servicos})
    r = amb.enviar("qual o valor do corte?")
    assert "Valor: sob consulta" in r and "R$" not in r


def test_depois_da_duvida_basta_dizer_o_dia(amb):
    amb.enviar("quanto tempo demora a coloração?")
    r = amb.enviar("amanhã")
    assert "Para Coloração em quarta-feira, 13 de janeiro" in r


def test_lista_de_servicos(amb):
    r = amb.enviar("quais serviços vocês fazem?")
    assert "Nossos serviços" in r
    assert "Corte: cerca de 45 min, R$ 50,00" in r
    assert "Escova: cerca de 60 min, a partir de R$ 60,00" in r
    assert "Coloração" in r


def test_pergunta_frequente_cadastrada(amb):
    r = amb.enviar("vocês aceitam pix?")
    assert r == "Aceitamos Pix, dinheiro e cartão de débito ou crédito."


def test_procedimento_nao_cadastrado_passa_para_humano(amb):
    r = amb.enviar("vocês fazem progressiva?")
    assert "responsável do salão" in r
    assert "não fazemos" not in r.lower()
    assert amb.conversa().estado == "com_humano"
    assert "procedimento não cadastrado" in amb.canal.ultimo_para(DONO)


def test_duvida_no_meio_da_escolha_mantem_as_opcoes(amb):
    amb.enviar("quero um corte amanhã à tarde")
    opcoes = amb.conversa().opcoes
    amb.enviar("aceita cartão?")
    respostas = [t for p, t in amb.canal.enviadas[-2:]]
    assert "Aceitamos Pix" in respostas[0] and "número da opção" in respostas[1]
    assert amb.conversa().opcoes == opcoes
    assert "Posso marcar Corte" in amb.enviar("1")


def test_duvida_na_confirmacao_lembra_do_sim(amb):
    amb.enviar("corte amanhã às 10h")
    amb.enviar("quanto custa?")
    assert "Valor: R$ 50,00" in amb.canal.enviadas[-2][1]
    assert "responda SIM" in amb.canal.enviadas[-1][1]
    assert amb.conversa().estado == "confirmando"
    amb.enviar("sim")
    [ev] = amb.cal.eventos.values()
    assert ev.inicio == dt(13, 10)


def test_gemini_recebe_temas_e_resposta_vem_do_cadastro(amb):
    enviados = []

    def tratar(req):
        enviados.append(json.loads(req.content))
        resposta = {"intencao": "duvida", "pergunta": "pagamento", "confianca": 0.9}
        return httpx.Response(
            200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(resposta)}]}}]}
        )

    amb.agente.interp = GeminiInterpretador(
        "chave", "modelo", cliente=httpx.Client(transport=httpx.MockTransport(tratar))
    )
    r = amb.enviar("Sou a Maria Souza, posso pagar no débito?")
    assert r == "Aceitamos Pix, dinheiro e cartão de débito ou crédito."
    corpo = json.dumps(enviados[0], ensure_ascii=False)
    assert "Maria" not in corpo and "Souza" not in corpo
    esquema = enviados[0]["generationConfig"]["responseSchema"]["properties"]
    assert esquema["pergunta"]["enum"] == ["pagamento", "lista_servicos"]
    assert "duvida" in esquema["intencao"]["enum"]


def test_gemini_ignora_pergunta_desconhecida(amb):
    def tratar(req):
        resposta = {"intencao": "duvida", "pergunta": "inventada", "confianca": 0.9}
        return httpx.Response(
            200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(resposta)}]}}]}
        )

    interp = GeminiInterpretador(
        "k", "m", cliente=httpx.Client(transport=httpx.MockTransport(tratar))
    )
    ctx = Contexto(hoje=dt(12, 10).date(), estado="livre", servicos=amb.config.servicos)
    assert interp.interpretar("?", ctx).pergunta is None
