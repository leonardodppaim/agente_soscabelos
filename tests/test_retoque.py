"""Testes de aceitação da spec 015 — Lembrete de retoque."""

from datetime import timedelta

import pytest

from agente_salao.avisos import rodar_avisos
from agente_salao.configuracoes import Configuracoes
from agente_salao.dominio import MensagemRecebida, NovoAgendamento
from agente_salao.painel.servico import Painel

from .conftest import CLIENTE, DONO, dt

CFG = Configuracoes(_env_file=None, tarefa_token="t")


def prazo(amb, **dias):
    servicos = [s.model_copy(update={"retoque_dias": dias.get(s.id)}) for s in amb.config.servicos]
    amb.agente.config = amb.config = amb.config.model_copy(update={"servicos": servicos})


def atender(amb, dias_atras, servico="corte", tel=CLIENTE):
    ini = amb.relogio.agora() - timedelta(days=dias_atras)
    s = amb.config.servico(servico)
    return amb.cal.criar(NovoAgendamento(ini, ini + timedelta(minutes=30), tel, "Maria Souza", s))


def autorizar(amb, tel=CLIENTE):
    amb.repo.salvar_nome_cliente(tel, "Maria Souza")
    amb.repo.salvar_convites(tel, True, amb.relogio.agora().isoformat())


def rodar(amb):
    return rodar_avisos(amb.agente, CFG).get("convites", 0)


def marcar(amb):
    amb.enviar("quero um corte amanhã às 10h")
    return amb.enviar("sim")


@pytest.fixture
def pronto(amb):
    prazo(amb, corte=30)
    autorizar(amb)
    return amb


# ------------------------------------------------------------------ autorização
@pytest.mark.parametrize(("resposta", "escolha"), [("SIM", True), ("não", False)])
def test_pergunta_uma_vez_e_guarda_a_resposta(amb, resposta, escolha):
    assert "Responda SIM ou NÃO" in marcar(amb)
    amb.enviar(resposta)
    c = amb.repo.obter_cliente(CLIENTE)
    assert c["convites"] is escolha and c["convites_em"].startswith("2027-01-12")
    amb.enviar("quero um corte sexta às 15h")
    assert "próximo retoque" not in amb.enviar("sim")


def test_sem_resposta_ou_outro_assunto_nao_aceita_nem_insiste(amb):
    marcar(amb)
    assert "R$" in amb.enviar("quanto custa a escova?")
    assert amb.repo.obter_cliente(CLIENTE)["convites"] is None
    amb.enviar("sim")
    assert amb.repo.obter_cliente(CLIENTE)["convites"] is None
    amb.enviar("quero um corte sexta às 15h")
    assert "próximo retoque" not in amb.enviar("sim")


def test_emoji_ou_obrigada_nao_e_autorizacao(amb):
    marcar(amb)
    amb.enviar("obrigada!")
    amb.enviar("👍")
    assert amb.repo.obter_cliente(CLIENTE)["convites"] is None


@pytest.mark.parametrize(
    "texto", ["PARAR", "não quero mais receber mensagens", "para de mandar convite", "sair"]
)
def test_parar_a_qualquer_momento(amb, texto):
    autorizar(amb)
    assert "não vai mais receber convites" in amb.enviar(texto)
    assert amb.repo.obter_cliente(CLIENTE)["convites"] is False


def test_parar_vale_com_o_dono_na_conversa_e_no_meio_da_marcacao(amb):
    autorizar(amb)
    amb.enviar("quero falar com um atendente")
    amb.enviar("parar")
    assert amb.repo.obter_cliente(CLIENTE)["convites"] is False
    assert "parar" in amb.canal.ultimo_para(DONO)


def test_parar_nao_perde_o_resto_do_pedido(amb):
    autorizar(amb)
    msgs = [
        MensagemRecebida(id=str(n), contato=CLIENTE, texto=t)
        for n, t in enumerate(["parar", "quanto custa o corte?"])
    ]
    amb.agente.processar_lote(msgs)
    textos = amb.canal.textos_para(CLIENTE)
    assert "não vai mais" in textos[0] and "R$" in textos[1]


@pytest.mark.parametrize("texto", ["quero cancelar meu horário", "não quero mais o corte"])
def test_cancelar_horario_nao_e_parar_convites(amb, texto):
    autorizar(amb)
    amb.enviar(texto)
    assert amb.repo.obter_cliente(CLIENTE)["convites"] is True


# ------------------------------------------------------------------ envio
def test_convida_7_dias_antes_uma_vez_e_explica_como_parar(pronto):
    atender(pronto, 22)
    assert rodar(pronto) == 0
    pronto.relogio.momento += timedelta(days=1)
    assert rodar(pronto) == 1
    assert pronto.canal.modelos == [(CLIENTE, "convite_retoque", ["Maria", "Corte"])]
    for _ in range(35):
        pronto.relogio.momento += timedelta(days=1)
        assert rodar(pronto) == 0, "não repete para o mesmo atendimento"


def test_na_janela_de_24_horas_o_texto_explica_como_parar(pronto):
    atender(pronto, 25)
    pronto.repo.registrar_ultima_mensagem(CLIENTE, pronto.relogio.agora().isoformat())
    rodar(pronto)
    assert "responda PARAR" in pronto.canal.ultimo_para(CLIENTE)


def test_quem_nao_deve_receber(pronto):
    atender(pronto, 25, "escova")  # serviço sem prazo
    assert rodar(pronto) == 0
    atender(pronto, 25, tel="5511977776666")  # não autorizou
    assert rodar(pronto) == 0
    atender(pronto, 25)
    futuro = atender(pronto, -40, "escova")  # qualquer horário futuro
    assert rodar(pronto) == 0
    pronto.cal.cancelar(futuro.id_evento)
    pronto.repo.salvar_convites(CLIENTE, False, "2027-01-12")
    assert rodar(pronto) == 0
    pronto.repo.salvar_convites(CLIENTE, True, "2027-01-12")
    assert rodar(pronto) == 1


def test_atendimento_antigo_nao_gera_convite(pronto):
    atender(pronto, 61)
    assert rodar(pronto) == 0


def test_varios_servicos_viram_um_convite_e_30_dias_de_intervalo(amb):
    prazo(amb, corte=30, escova=32, coloracao=45)
    autorizar(amb)
    for s in ("corte", "escova", "coloracao"):
        atender(amb, 26, s)
    assert rodar(amb) == 1 and amb.canal.modelos[0][2][1] == "Corte e Escova"
    amb.relogio.momento += timedelta(days=15)
    assert rodar(amb) == 0, "a coloração está no prazo, mas faz só 15 dias"
    amb.relogio.momento += timedelta(days=15)
    assert rodar(amb) == 1 and amb.canal.modelos[1][2][1] == "Coloração"


def test_espera_a_conversa_com_o_dono_e_o_horario(pronto):
    atender(pronto, 25)
    pronto.enviar("quero falar com um atendente")
    assert rodar(pronto) == 0
    pronto.relogio.momento = dt(13, 20)
    assert rodar(pronto) == 0
    pronto.relogio.momento = dt(17, 10)  # domingo
    assert rodar(pronto) == 0
    pronto.relogio.momento = dt(18, 9)
    assert rodar(pronto) == 1


def test_no_maximo_20_por_dia(pronto):
    for n in range(23):
        tel = f"55119700000{n:02}"
        autorizar(pronto, tel)
        atender(pronto, 25, tel=tel)
    assert rodar(pronto) == 20
    assert rodar(pronto) == 0
    pronto.relogio.momento += timedelta(days=1)
    assert rodar(pronto) == 3


def test_falha_no_envio_tenta_de_novo(pronto, monkeypatch):
    atender(pronto, 25)
    with monkeypatch.context() as m:
        m.setattr(pronto.canal, "enviar_modelo", lambda *_: 1 / 0)
        assert rodar(pronto) == 0
    assert rodar(pronto) == 1


# ------------------------------------------------------------------ resposta e painel
@pytest.mark.parametrize("texto", ["sim", "Quero", "quero marcar"])
def test_resposta_sim_oferece_horarios_do_servico(pronto, texto):
    atender(pronto, 25)
    rodar(pronto)
    pronto.relogio.momento += timedelta(days=2)
    assert "Para Corte em" in pronto.enviar(texto)
    pronto.enviar("1")
    pronto.enviar("sim")
    [c] = Painel(pronto.agente, "m").convites()
    assert c["cliente"] == "Maria Souza" and c["servicos"] == ["Corte"]
    assert c["marcou_em"].startswith("2027-01-14")


def test_resposta_nao_agradece_e_para_ali(pronto):
    atender(pronto, 25)
    rodar(pronto)
    assert "obrigado por avisar" in pronto.enviar("não")
    assert pronto.conversa().acao is None


def test_falta_nao_conta_e_pode_ser_desfeita(pronto):
    ev = atender(pronto, 25)
    p = Painel(pronto.agente, "m")
    p.marcar_falta(ev.id_evento, True)
    assert p.cliente(CLIENTE)["passados"][0]["faltou"]
    assert rodar(pronto) == 0
    p.marcar_falta(ev.id_evento, False)
    assert rodar(pronto) == 1


def test_apagar_dados_apaga_os_convites(pronto):
    atender(pronto, 25)
    rodar(pronto)
    Painel(pronto.agente, "m").apagar_cliente(CLIENTE)
    assert pronto.repo.listar_registros("convites_enviados") == []
    assert pronto.repo.obter_cliente(CLIENTE) is None
