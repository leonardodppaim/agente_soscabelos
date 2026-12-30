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
    assert "Prontinho! ✅ Corte marcado" in r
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


def _avisos_ao_dono(amb):
    return amb.canal.textos_para(DONO)


def test_audio_transcrito_segue_como_texto(amb):
    r = amb.audio("quero um corte amanhã às 10h")
    assert "Posso marcar Corte" in r
    assert "texto" not in r
    amb.enviar("sim")
    assert len(amb.cal.eventos) == 1
    assert amb.conversa().estado != "com_humano"


def test_audio_nao_vai_ao_modelo_e_texto_vai_sem_nome(amb):
    """O interpretador só recebe a transcrição (texto), nunca o áudio."""
    recebidos = []
    original = amb.agente.interp.interpretar
    amb.agente.interp.interpretar = lambda t, c: recebidos.append(t) or original(t, c)
    amb.audio("oi, aqui é a Maria Souza, quero um corte amanhã às 10h")
    assert recebidos and all(isinstance(t, str) for t in recebidos)
    assert "Maria" not in recebidos[0]


def test_audio_que_falha_passa_para_o_dono(amb):
    r = amb.audio(None)
    assert "responsável" in r and "texto" not in r and "escrev" not in r
    assert amb.conversa().estado == "com_humano"
    aviso = _avisos_ao_dono(amb)[0]
    assert "não consegui transcrever o áudio" in aviso


def test_audio_com_transcricao_incerta_passa_para_o_dono_com_o_texto(amb):
    r = amb.audio("quero um corchi amanhã", confianca=0.3)
    assert "responsável" in r
    assert amb.conversa().estado == "com_humano"
    aviso = _avisos_ao_dono(amb)[0]
    assert "incerta" in aviso and "quero um corchi amanhã" in aviso


def test_audio_vazio_passa_para_o_dono(amb):
    amb.audio("   ")
    assert amb.conversa().estado == "com_humano"
    assert "não reconheci fala" in _avisos_ao_dono(amb)[0]


def test_audio_sem_confianca_informada_e_aceito(amb):
    r = amb.audio("quero um corte amanhã às 10h", confianca=None)
    assert "Posso marcar Corte" in r


def test_audio_que_nao_baixa_passa_para_o_dono(amb):
    amb.enviar("", tipo="audio", midia_id="nao-existe")
    assert amb.conversa().estado == "com_humano"
    assert "baixar" in _avisos_ao_dono(amb)[0]


def test_audio_nao_entendido_passa_para_o_dono_na_hora(amb):
    r = amb.audio("blá blá blá")
    assert "responsável" in r
    assert amb.conversa().estado == "com_humano"
    aviso = _avisos_ao_dono(amb)[0]
    assert "não entendeu o áudio" in aviso and "blá blá blá" in aviso


def test_foto_com_legenda_vira_texto(amb):
    r = amb.enviar("quero um corte amanhã às 10h", tipo="image", midia_id="f1")
    assert "Posso marcar Corte" in r


def test_foto_sem_legenda_passa_para_o_dono(amb):
    r = amb.enviar("", tipo="image", midia_id="f1")
    assert r.startswith("Recebi sua foto!") and "texto" not in r
    assert amb.conversa().estado == "com_humano"
    aviso = _avisos_ao_dono(amb)[0]
    assert "foto sem legenda" in aviso
    assert amb.canal.encaminhadas[0][1]["midia_id"] == "f1"  # spec 013


def test_figurinha_e_reacao_sao_ignoradas(amb):
    assert amb.enviar("", tipo="sticker", midia_id="s1") == ""
    assert amb.enviar("", tipo="reaction") == ""
    assert amb.conversa() is None
    assert not _avisos_ao_dono(amb)


def test_com_humano_dono_recebe_transcricao_e_legenda(amb):
    amb.enviar("quero falar com uma pessoa")
    amb.audio("pode ser às 15h?")
    amb.enviar("olha esse corte", tipo="image", midia_id="f2")
    amb.enviar("", tipo="video", midia_id="v1")
    assert _avisos_ao_dono(amb)[-1].endswith("(áudio) pode ser às 15h?")
    _, foto, video = [m["legenda"] for _, m in amb.canal.encaminhadas]
    assert foto.endswith("(foto) olha esse corte") and video.endswith("(vídeo)")


def test_dono_marca_para_cliente(amb):
    r = amb.enviar("#marcar 5511977776666 João Lima: corte quinta às 9h", contato=DONO, nome="Dono")
    assert "Posso marcar Corte para João Lima" in r
    r = amb.enviar("sim", contato=DONO, nome="Dono")
    assert "Prontinho!" in r
    [ev] = amb.cal.eventos.values()
    assert ev.telefone == "5511977776666" and ev.nome_cliente == "João Lima"
    assert "João Lima" in amb.canal.ultimo_para("5511977776666")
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
