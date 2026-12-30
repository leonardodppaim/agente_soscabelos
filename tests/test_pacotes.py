"""Testes de aceitação da spec 016 — Pacotes, sessões e parcelas."""

from datetime import date, timedelta

import pytest

from agente_salao.avisos import rodar_avisos
from agente_salao.configuracoes import Configuracoes
from agente_salao.dominio import NovoAgendamento
from agente_salao.exclusao import apagar_a_pedido, apagar_antigos
from agente_salao.painel.servico import ErroPainel, Painel
from agente_salao.painel.vendas import DadosCobranca, DadosPacote, DadosParcela, DadosVenda

from .conftest import CLIENTE, DONO, dt

CFG = Configuracoes(_env_file=None, tarefa_token="t")
PACOTE = {"nome": "Cronograma", "servico_id": "corte", "sessoes": 2, "preco": 200}


@pytest.fixture
def p(amb):
    amb.repo.salvar_nome_cliente(CLIENTE, "Maria Souza")
    painel = Painel(amb.agente, "m")
    painel.vendas.salvar_pacote(None, DadosPacote(**PACOTE))
    painel.vendas.salvar_cobranca(DadosCobranca(chave_pix="pix@salao", lembrete_parcela=True))
    return painel


def vender(p, *parcelas):
    itens = [DadosParcela(valor=v, vence=date(2027, 1, d)) for v, d in parcelas]
    return p.vendas.vender(DadosVenda(cliente=CLIENTE, pacote_id="cronograma", parcelas=itens))


def atender(amb, dias_atras=1, servico="corte"):
    ini = amb.relogio.agora() - timedelta(days=dias_atras)
    s = amb.config.servico(servico)
    fim = ini + timedelta(minutes=30)
    return amb.cal.criar(NovoAgendamento(ini, fim, CLIENTE, "Maria", s)).id_evento


def rodar(amb):
    return rodar_avisos(amb.agente, CFG)["parcelas"]


# ------------------------------------------------------------------ vendas
def test_soma_diferente_nao_salva(p, amb):
    with pytest.raises(ErroPainel, match="somam R\\$ 199,99, mas o pacote custa R\\$ 200,00"):
        vender(p, (100, 15), (99.99, 30))
    assert amb.repo.listar_registros("vendas") == []
    assert len(vender(p, (66.67, 15), (66.67, 20), (66.66, 30))["parcelas"]) == 3


def test_preco_novo_nao_muda_venda_antiga(p):
    vender(p, (200, 15))
    p.vendas.salvar_pacote("cronograma", DadosPacote(**{**PACOTE, "preco": 300, "sessoes": 9}))
    p.vendas.tirar_pacote("cronograma")
    [v] = p.vendas.listar()
    assert (v["total"], v["sessoes"], v["pacote"]) == (200, 2, "Cronograma")


def test_apagar_so_a_venda_registrada_por_engano(p, amb):
    v = vender(p, (200, 15))
    p.vendas.pagar(v["id"], 0, "pix")
    with pytest.raises(ErroPainel, match="Desfaça"):
        p.vendas.apagar(v["id"])
    p.vendas.pagar(v["id"], 0, None)
    evento = atender(amb)
    p.vendas.descontar(evento)
    with pytest.raises(ErroPainel, match="Desfaça"):
        p.vendas.apagar(v["id"])
    p.vendas.desfazer_desconto(evento)
    p.vendas.apagar(v["id"])
    assert p.vendas.listar() == []
    assert amb.repo.auditoria[-1]["acao"] == "painel_apagou_venda"
    amb.relogio.momento = dt(13, 10)
    assert rodar(amb) == 0


# ------------------------------------------------------------------ sessões
def test_descontar_desfazer_e_esgotar(p, amb):
    vender(p, (200, 15))
    a, b, c = (atender(amb, n) for n in (3, 2, 1))
    assert p.vendas.descontar(a) == 1
    with pytest.raises(ErroPainel, match="já foi descontado"):
        p.vendas.descontar(a)
    assert p.vendas.descontar(b) == 0
    with pytest.raises(ErroPainel, match="não tem mais sessões"):
        p.vendas.descontar(c)
    assert p.vendas.desfazer_desconto(a) == 1
    passados = {e["id"]: e["pacote"] for e in p.cliente(CLIENTE)["passados"]}
    assert passados == {a: "disponivel", b: "descontada", c: "disponivel"}


def test_so_desconta_o_servico_do_pacote_e_o_que_ja_passou(p, amb):
    vender(p, (200, 15))
    with pytest.raises(ErroPainel, match="deste serviço"):
        p.vendas.descontar(atender(amb, 1, "escova"))
    with pytest.raises(ErroPainel, match="já passou"):
        p.vendas.descontar(atender(amb, -1))


# ------------------------------------------------------------------ conversa
@pytest.mark.parametrize(
    "texto",
    [
        "quantas sessões eu ainda tenho?",
        "quando vence minha parcela?",
        "qual minha próxima parcela",
    ],
)
def test_cliente_consulta_so_o_que_e_dela(p, amb, texto):
    vender(p, (100, 15), (100, 30))
    p.vendas.descontar(atender(amb))
    r = amb.enviar(texto)
    assert "restam 1 de 2 sessões" in r and "R$ 100,00" in r and "15 de janeiro" in r
    outra = amb.enviar(texto, contato="5511977776666", nome="Ana")
    assert "Não encontrei pacote" in outra
    assert amb.conversa("5511977776666").estado == "com_humano"


@pytest.mark.parametrize(
    "texto",
    ["já paguei a parcela", "fiz o pix agora", "segue o comprovante", "o valor está errado",
     "me dá mais prazo?", "posso pagar semana que vem?"],
)  # fmt: skip
def test_assunto_de_pagamento_vai_para_o_dono(p, amb, texto):
    vender(p, (200, 15))
    amb.enviar(texto)
    assert amb.conversa().estado == "com_humano"
    assert "pagamento" in amb.canal.ultimo_para(DONO)
    assert p.vendas.listar()[0]["parcelas"][0]["paga_em"] is None


def test_foto_sem_pedido_de_quem_deve_vai_para_o_dono(p, amb):
    amb.enviar("obrigada!", tipo="image", midia_id="x")
    assert amb.conversa().estado == "livre", "sem parcela em aberto, segue normal"
    vender(p, (200, 15))
    amb.enviar("quero um corte assim amanhã", tipo="image", midia_id="y")
    assert amb.conversa().estado != "com_humano"
    amb.enviar("obrigada!", tipo="image", midia_id="z")
    assert amb.conversa().estado == "com_humano"
    assert amb.canal.encaminhadas[-1][1]["midia_id"] == "z"


def test_valores_nao_vao_para_a_ia(p, amb, monkeypatch):
    vender(p, (200, 15))
    vistos = []
    original = amb.agente.interp.interpretar
    monkeypatch.setattr(
        amb.agente.interp, "interpretar", lambda t, c: vistos.append((t, c)) or original(t, c)
    )
    amb.enviar("quando vence minha parcela?")
    assert "200" not in repr(vistos) and "pix@salao" not in repr(vistos)


# ------------------------------------------------------------------ parcelas
def test_lembrete_3_dias_antes_uma_vez(p, amb):
    vender(p, (100, 16), (100, 30))
    amb.relogio.momento = dt(12, 11)
    assert rodar(amb) == 0
    amb.relogio.momento = dt(13, 10)
    assert rodar(amb) == 1
    [(tel, modelo, params)] = amb.canal.modelos
    assert (tel, modelo) == (CLIENTE, "lembrete_parcela")
    assert params == ["Maria", "R$ 100,00", "Cronograma", "sábado, 16 de janeiro", "pix@salao"]
    assert rodar(amb) == 0
    assert "Combinado" in amb.enviar("ok")
    amb.relogio.momento = dt(20, 10)
    assert rodar(amb) == 0, "vencida não gera cobrança"
    [v] = p.vendas.listar()
    assert v["parcelas"][0]["vencida"] and not v["parcelas"][1]["vencida"]


def test_paga_nao_e_lembrada_e_da_para_desfazer(p, amb):
    v = vender(p, (200, 15))
    v = p.vendas.pagar(v["id"], 0, "pix")
    assert v["parcelas"][0]["forma"] == "pix"
    assert v["parcelas"][0]["paga_em"].startswith("2027-01-12")
    amb.relogio.momento = dt(13, 10)
    assert rodar(amb) == 0
    p.vendas.pagar(v["id"], 0, None)
    assert rodar(amb) == 1


def test_lembrete_exige_chave_pix(p, amb):
    with pytest.raises(ErroPainel, match="chave Pix"):
        p.vendas.salvar_cobranca(DadosCobranca(chave_pix=" ", lembrete_parcela=True))
    p.vendas.salvar_cobranca(DadosCobranca(chave_pix="pix@salao"))
    vender(p, (200, 15))
    amb.relogio.momento = dt(13, 10)
    assert rodar(amb) == 0, "desligado"


def test_falha_no_lembrete_tenta_de_novo(p, amb, monkeypatch):
    vender(p, (200, 15))
    amb.relogio.momento = dt(13, 10)
    with monkeypatch.context() as m:
        m.setattr(amb.canal, "enviar_modelo", lambda *_: 1 / 0)
        assert rodar(amb) == 0
    assert rodar(amb) == 1


# ------------------------------------------------------------------ exclusão
def test_pendencia_impede_exclusao_automatica(p, amb):
    amb.repo.clientes_em[CLIENTE] = dt(1, 10)
    v = vender(p, (200, 15))
    amb.relogio.momento += timedelta(days=500)
    assert apagar_antigos(amb.agente, 365, 50) == 0
    p.vendas.pagar(v["id"], 0, "dinheiro")
    amb.relogio.momento += timedelta(days=500)
    assert apagar_antigos(amb.agente, 365, 50) == 0, "ainda há sessões"


def test_pedido_de_exclusao_avisa_o_dono_antes(p, amb):
    vender(p, (200, 15))
    assert p.apagar_cliente(CLIENTE) == [
        "2 sessões do pacote Cronograma",
        "1 parcela em aberto do pacote Cronograma",
    ]
    assert "ainda tem 2 sessões" in apagar_a_pedido(amb.agente, CLIENTE)
    assert amb.repo.listar_registros("vendas")
    assert p.apagar_cliente(CLIENTE, confirmado=True) == []
    assert amb.repo.listar_registros("vendas") == []
