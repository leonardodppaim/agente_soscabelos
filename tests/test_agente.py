"""Testes de aceitação da spec 004 — Agente de conversa."""

import json

import httpx

from agente_salao.agente.interpretador import Contexto, GeminiInterpretador

from .conftest import CLIENTE, DONO, dt


def test_marcar_do_pedido_a_confirmacao(amb):
    r = amb.enviar("Oi, quero marcar um corte amanhã à tarde")
    assert "quarta-feira, 13 de janeiro" in r and "1) 13:00" in r
    assert amb.cal.eventos == {}
    r = amb.enviar("2")
    assert "Posso marcar Corte em quarta-feira, 13 de janeiro, às 13:15?" in r
    assert amb.cal.eventos == {}, "nada é criado antes da confirmação"
    r = amb.enviar("sim")
    assert "Pronto! Corte marcado" in r
    [ev] = amb.cal.eventos.values()
    assert (ev.inicio, ev.fim) == (dt(13, 13, 15), dt(13, 14))
    assert ev.telefone == CLIENTE and ev.nome_cliente == "Maria Souza" and ev.servico_id == "corte"
    assert ev.titulo == "Corte — Maria Souza"
    assert amb.repo.auditoria[-1]["acao"] == "marcou"


def test_pergunta_o_servico_quando_falta(amb):
    r = amb.enviar("quero marcar um horário")
    assert "Qual serviço" in r
    r = amb.enviar("escova")
    assert "Para Escova" in r


def test_horario_ocupado_oferece_alternativas_proximas(amb):
    amb.cal.adicionar_evento_manual(dt(13, 15), dt(13, 16))
    r = amb.enviar("corte amanhã às 15h")
    assert "15:00 não está disponível" in r
    assert "14:15" in r and "16:00" in r


def test_horario_livre_pedido_direto_pede_confirmacao(amb):
    r = amb.enviar("corte quinta às 10h")
    assert "quinta-feira, 14 de janeiro, às 10:00" in r and "SIM" in r


def test_horario_ocupado_entre_oferta_e_confirmacao(amb):
    amb.enviar("corte amanhã às 10h")
    amb.cal.adicionar_evento_manual(dt(13, 10), dt(13, 11))  # dono ocupou pelo Calendar
    r = amb.enviar("sim")
    assert "acabou de ser ocupado" in r
    assert all(not e.criado_pelo_agente for e in amb.cal.eventos.values())


def test_nao_entender_duas_vezes_passa_para_humano(amb):
    amb.enviar("blablabla")
    r = amb.enviar("xyzxyz")
    assert "responsável" in r
    assert amb.conversa().estado == "com_humano"
    assert "não entendeu" in amb.canal.ultimo_para(DONO)


def test_negar_na_confirmacao_nao_cria(amb):
    amb.enviar("corte amanhã às 10h")
    r = amb.enviar("não")
    assert "não mexi" in r and amb.cal.eventos == {}


def _marcar(amb, texto="corte amanhã às 10h"):
    amb.enviar(texto)
    amb.enviar("sim")
    return next(iter(amb.cal.eventos.values()))


def test_cancelar_com_antecedencia(amb):
    ev = _marcar(amb)
    r = amb.enviar("quero cancelar")
    assert "Quer mesmo cancelar" in r
    r = amb.enviar("sim")
    assert "cancelei" in r and ev.id_evento not in amb.cal.eventos


def test_cancelar_em_cima_da_hora_passa_para_humano(amb):
    ev = _marcar(amb)
    amb.relogio.momento = dt(13, 9)  # falta 1 hora
    r = amb.enviar("preciso cancelar")
    assert "responsável" in r and ev.id_evento in amb.cal.eventos
    assert amb.conversa().estado == "com_humano"


def test_remarcar(amb):
    ev = _marcar(amb)
    r = amb.enviar("quero remarcar")
    assert "Para qual dia" in r
    r = amb.enviar("sexta às 16h")
    assert "Posso remarcar para Corte" in r
    amb.enviar("sim")
    assert amb.cal.eventos[ev.id_evento].inicio == dt(15, 16)
    assert len(amb.cal.eventos) == 1


def test_consultar(amb):
    _marcar(amb)
    r = amb.enviar("quais são meus horários?")
    assert "Corte: quarta-feira, 13 de janeiro, às 10:00" in r


def test_midia_pede_texto(amb):
    r = amb.enviar("", tipo="audio")
    assert "texto" in r


def test_dono_marca_para_cliente(amb):
    r = amb.enviar("#marcar 5511977776666 João Lima: corte quinta às 9h", contato=DONO, nome="Dono")
    assert "Posso marcar Corte para João Lima" in r
    r = amb.enviar("sim", contato=DONO, nome="Dono")
    assert "Pronto!" in r
    [ev] = amb.cal.eventos.values()
    assert ev.telefone == "5511977776666" and ev.nome_cliente == "João Lima"
    [(contato, _, parametros)] = amb.canal.modelos
    assert contato == "5511977776666" and parametros[0] == "João Lima"
    assert amb.conversa(DONO).procuracao_telefone is None


def test_conversa_expira_depois_de_2_horas(amb):
    amb.enviar("corte amanhã às 10h")
    amb.relogio.momento = dt(12, 13)
    r = amb.enviar("sim")
    assert "nada pendente" in r and amb.cal.eventos == {}


def test_nome_e_telefone_nao_vao_para_o_modelo(amb):
    enviados = []

    def tratar(req: httpx.Request) -> httpx.Response:
        enviados.append(req.content.decode())
        resposta = {
            "intencao": "marcar",
            "servico": "corte",
            "data": "2027-01-13",
            "hora": None,
            "periodo": "tarde",
            "opcao": None,
            "confianca": 0.9,
        }
        return httpx.Response(
            200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(resposta)}]}}]}
        )

    amb.agente.interp = GeminiInterpretador(
        "chave", "modelo", cliente=httpx.Client(transport=httpx.MockTransport(tratar))
    )
    r = amb.enviar("Sou a Maria Souza, meu número é 11 98888-7777, quero corte amanhã à tarde")
    assert "1) 13:00" in r
    corpo = enviados[0]
    assert "Maria" not in corpo and "Souza" not in corpo
    assert "98888" not in corpo and CLIENTE not in corpo


def test_gemini_com_falha_usa_regras(amb):
    def falha(req):
        return httpx.Response(500)

    interp = GeminiInterpretador(
        "k", "m", cliente=httpx.Client(transport=httpx.MockTransport(falha))
    )
    ctx = Contexto(hoje=dt(12, 10).date(), estado="livre", servicos=amb.config.servicos)
    assert interp.interpretar("quero cancelar", ctx).intencao == "cancelar"


def test_dono_marca_e_aviso_ao_cliente_falha(amb):
    """Spec 006: falha ao avisar o cliente não desfaz nem esconde o agendamento."""
    from agente_salao.whatsapp.meta import ErroEnvioWhatsApp

    joana = "5511977776666"
    texto_original, modelo_original = amb.canal.enviar_texto, amb.canal.enviar_modelo

    def falhar_para_joana(original):
        def enviar(contato, *args):
            if contato == joana:
                raise ErroEnvioWhatsApp('{"error":{"code":131047}}')
            original(contato, *args)

        return enviar

    amb.canal.enviar_texto = falhar_para_joana(texto_original)
    amb.canal.enviar_modelo = falhar_para_joana(modelo_original)

    r = amb.enviar("#marcar 5511977776666 Joana: corte quarta às 15h", contato=DONO, nome="Dono")
    assert "Posso marcar Corte para Joana" in r
    amb.enviar("sim", contato=DONO, nome="Dono")

    [ev] = amb.cal.eventos.values()
    assert ev.telefone == joana and ev.nome_cliente == "Joana"
    respostas = amb.canal.textos_para(DONO)
    assert any("Pronto! Corte marcado" in t for t in respostas)
    assert "Marcado, mas não consegui avisar o cliente pelo WhatsApp." in respostas[-1]
    conversa = amb.conversa(DONO)
    assert conversa.estado == "livre" and conversa.procuracao_telefone is None
    assert any(a["acao"] == "aviso_cliente_falhou" for a in amb.repo.auditoria)


def test_dono_marca_e_cliente_recebe_modelo_aprovado(amb):
    """Spec 003: fora da janela de 24 horas, só modelos aprovados."""
    amb.enviar("#marcar 5511977776666 Joana: corte quarta às 15h", contato=DONO, nome="Dono")
    amb.enviar("sim", contato=DONO, nome="Dono")
    assert amb.canal.textos_para("5511977776666") == []
    [(contato, nome, parametros)] = amb.canal.modelos
    assert contato == "5511977776666" and nome == "aviso_agendamento"
    assert parametros == [
        "Joana",
        "Corte",
        amb.config.nome,
        "marcado",
        "quarta-feira, 13 de janeiro",
        "15:00",
    ]
