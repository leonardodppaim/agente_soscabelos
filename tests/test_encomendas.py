"""Testes de aceitação da spec 017 — Produtos e encomendas."""

import json
from datetime import timedelta

import httpx
import pytest

from agente_salao.agente.interpretador import GeminiInterpretador
from agente_salao.avisos import rodar_avisos
from agente_salao.configuracoes import Configuracoes
from agente_salao.dominio import MensagemRecebida
from agente_salao.exclusao import apagar_antigos
from agente_salao.painel.produtos import DadosChegada, DadosEncomenda, DadosProduto
from agente_salao.painel.servico import ErroPainel, Painel

from .conftest import CLIENTE, DONO, dt

CFG = Configuracoes(_env_file=None, tarefa_token="t")
ANA = "5511977776666"


def prod(nome, preco, **k):
    return DadosProduto(nome=nome, preco=preco, **k)


@pytest.fixture
def p(amb):
    painel = Painel(amb.agente, "m")
    s = painel.produtos.salvar
    s(None, prod("Shampoo Hidratante", 45, tamanho="300 ml", descricao="Para cabelo seco."))
    s(None, prod("Shampoo Hidratante", 90, tamanho="1 litro"))
    s(None, prod("Óleo de Argan", 60, linha="Divina"))
    return painel


def pedir(p, qtd=1, tel="11 97777-6666", nome="Ana", produto="oleo_de_argan"):
    dados = DadosEncomenda(telefone=tel, nome=nome, produto_id=produto, quantidade=qtd)
    return p.produtos.encomendar(dados)


def abertas(amb):
    return [e for e in amb.repo.listar_registros("encomendas") if e["situacao"] != "cancelada"]


# ------------------------------------------------------------------ catálogo
def test_pergunta_usa_so_o_cadastro_e_sim_continua(p, amb):
    r = amb.enviar("quanto custa o shampoo hidratante de 300ml?")
    assert "Para cabelo seco." in r and "R$ 45,00" in r
    assert "Posso encomendar 2 × Shampoo Hidratante (300 ml)? Total: R$ 90,00" in amb.enviar("2")
    amb.enviar("sim")
    [e] = abertas(amb)
    assert (e["quantidade"], e["preco"], e["cliente"], e["nome"]) == (2, 45, CLIENTE, "Maria Souza")


def test_fora_de_linha_sai_da_conversa_e_encomenda_continua(p, amb):
    e = pedir(p)
    p.produtos.salvar("oleo_de_argan", prod("Óleo de Argan", 60, linha="Divina", ativo=False))
    amb.enviar("quero comprar óleo de argan")
    assert amb.conversa().estado == "com_humano"
    assert p.produtos.listar()["encomendas"][0]["id"] == e["id"]


@pytest.mark.parametrize(
    ("texto", "motivo"),
    [
        ("vocês vendem máscara de carvão?", "não está no cadastro"),
        ("quero encomendar um secador", "não está no cadastro"),
        ("qual shampoo é bom para o meu cabelo?", "opinião"),
        ("você me recomenda o óleo de argan?", "opinião"),
    ],
)
def test_fora_do_cadastro_ou_indicacao_vai_para_o_dono(p, amb, texto, motivo):
    amb.enviar(texto)
    assert amb.conversa().estado == "com_humano"
    assert motivo in amb.canal.ultimo_para(DONO)


def test_lista_de_produtos(p, amb):
    r = amb.enviar("quais produtos vocês vendem?")
    assert r.count("R$") == 3 and "3) Óleo de Argan (Divina): R$ 60,00" in r
    assert "Posso encomendar 1 × Óleo de Argan" in amb.enviar("3")


# ------------------------------------------------------------------ encomenda
def test_nome_ambiguo_mostra_opcoes(p, amb):
    r = amb.enviar("quero comprar 2 shampoos hidratantes")
    assert "1) Shampoo Hidratante (300 ml)" in r and "2) Shampoo Hidratante (1 litro)" in r
    assert "2 × Shampoo Hidratante (1 litro)? Total: R$ 180,00" in amb.enviar("2")
    assert abertas(amb) == [], "nada sem o SIM"
    assert "Encomenda registrada" in amb.enviar("sim")


def test_mudar_quantidade_ou_desistir_antes_do_sim(p, amb):
    amb.enviar("quero encomendar o óleo de argan")
    assert "3 × Óleo de Argan" in amb.enviar("na verdade 3")
    assert "não registrei nada" in amb.enviar("não")
    assert abertas(amb) == []
    amb.enviar("quero encomendar o óleo de argan")
    assert "registrada" not in amb.enviar("👍")
    amb.enviar("cancela")
    assert abertas(amb) == []


def test_preco_da_encomenda_e_o_que_a_cliente_viu(p, amb):
    amb.enviar("quero encomendar o óleo de argan")
    p.produtos.salvar("oleo_de_argan", prod("Óleo de Argan", 70, linha="Divina"))
    assert "R$ 70,00" in amb.enviar("sim") and abertas(amb) == []
    amb.enviar("sim")
    p.produtos.salvar("oleo_de_argan", prod("Óleo de Argan", 99, linha="Divina"))
    assert abertas(amb)[0]["preco"] == 70


def test_retomada_nao_duplica(p, amb):
    amb.enviar("quero encomendar o óleo de argan")
    antes = amb.conversa()
    sim = MensagemRecebida(id="sim1", contato=CLIENTE, texto="sim")
    amb.agente.processar(sim)
    amb.repo.salvar_conversa(antes)
    amb.agente.processar_lote([sim], retomada=True)
    assert len(abertas(amb)) == 1


def test_nao_perde_o_horario_que_estava_marcando(p, amb):
    amb.enviar("quero um corte amanhã às 10h")
    r = amb.enviar("quero comprar o óleo de argan")
    assert "vamos terminar" in r and "responda SIM" in r
    assert "Prontinho" in amb.enviar("sim") and len(amb.cal.eventos) == 1


def test_servico_continua_sendo_servico(p, amb):
    p.produtos.salvar(None, prod("Escova Térmica", 80))
    assert "Para Escova em" in amb.enviar("quero uma escova")
    assert "R$ 80,00" in amb.enviar("quanto custa a escova térmica?", contato=ANA, nome="Ana")


def test_consultar_e_cancelar(p, amb):
    assert "Não encontrei" in amb.enviar("minha encomenda chegou?")
    e = pedir(p, tel=CLIENTE, nome="Maria Souza")
    pedir(p)  # de outra cliente
    r = amb.enviar("minha encomenda já chegou?")
    assert r.count("Óleo") == 1 and "anotada" in r
    assert "Quer mesmo cancelar" in amb.enviar("quero cancelar minha encomenda")
    assert "cancelei" in amb.enviar("sim")
    assert amb.repo.obter_registro("encomendas", e["id"])["situacao"] == "cancelada"


def test_cancelar_a_ja_comprada_vai_para_o_dono(p, amb):
    e = pedir(p, tel=CLIENTE, nome="Maria Souza")
    amb.enviar("quero cancelar minha encomenda")
    p.produtos.comprar([e["id"]])
    amb.enviar("sim")
    assert amb.conversa().estado == "com_humano"
    assert "já comprada" in amb.canal.ultimo_para(DONO)
    assert abertas(amb)[0]["situacao"] == "comprada"


def test_cancelar_escolhe_entre_varias(p, amb):
    pedir(p, tel=CLIENTE, nome="Maria Souza")
    pedir(p, tel=CLIENTE, nome="Maria Souza", produto="shampoo_hidratante_300_ml")
    assert "1) " in amb.enviar("quero cancelar meu pedido")
    assert "Shampoo" in amb.enviar("2")
    amb.enviar("sim")
    assert [e["produto_id"] for e in abertas(amb)] == ["oleo_de_argan"]


# ------------------------------------------------------------------ compras e entrega
def test_lista_soma_e_pedido_novo_fica_para_a_proxima(p, amb):
    pedir(p, 2)
    pedir(p, 1, tel="11 96666-5555", nome="Bia")
    [g] = p.produtos.listar()["compras"]
    assert g["quantidade"] == 3
    pedir(p, 4, tel="11 95555-4444", nome="Clara")
    assert p.produtos.comprar(g["ids"]) == 2
    lista = p.produtos.listar()
    assert lista["compras"][0]["quantidade"] == 4 and lista["a_chegar"][0]["quantidade"] == 3


def test_chegada_parcial_avisa_quem_pediu_primeiro(p, amb):
    ids = []
    for n, (tel, qtd) in enumerate([(ANA, 2), ("5511966665555", 1), ("5511955554444", 1)]):
        ids.append(pedir(p, qtd, tel=tel, nome=f"Cliente {n}")["id"])
        amb.relogio.momento += timedelta(minutes=1)
    p.produtos.comprar(ids)
    chegada = DadosChegada(produto_id="oleo_de_argan", quantidade=3)
    r = p.produtos.chegou(chegada)
    assert r == {"avisadas": 2, "falhas": [], "sobra": 0, "esperando": 1}
    assert [(c, m, x[1]) for c, m, x in amb.canal.modelos] == [
        (ANA, "encomenda_chegou", "2 × Óleo de Argan (Divina)"),
        ("5511966665555", "encomenda_chegou", "1 × Óleo de Argan (Divina)"),
    ]
    p.produtos.chegou(DadosChegada(produto_id="oleo_de_argan", quantidade=1))
    assert amb.canal.modelos[-1][0] == "5511955554444"


def test_aviso_que_falha_aparece_e_entrega_registra_pagamento(p, amb, monkeypatch):
    e = pedir(p)
    p.produtos.comprar([e["id"]])
    monkeypatch.setattr(amb.canal, "enviar_modelo", lambda *_: 1 / 0)
    assert p.produtos.chegou(DadosChegada(produto_id="oleo_de_argan", quantidade=1))["falhas"] == [
        "Ana"
    ]
    assert p.produtos.listar()["encomendas"][0]["avisada"] is False
    p.produtos.entregar(e["id"], "pix")
    e = amb.repo.obter_registro("encomendas", e["id"])
    assert e["situacao"] == "entregue" and e["paga"] and e["forma"] == "pix"
    with pytest.raises(ErroPainel):
        p.produtos.entregar(e["id"], None)


def test_resumo_as_18h_so_com_encomenda_nova(p, amb):
    pedir(p, 2)
    rodar_avisos(amb.agente, CFG)
    assert amb.canal.textos_para(DONO) == []
    amb.relogio.momento = dt(12, 18, 10)
    assert rodar_avisos(amb.agente, CFG) == {"resumo": 1}
    assert "2 × Óleo de Argan" in amb.canal.ultimo_para(DONO)
    amb.relogio.momento = dt(13, 18, 10)
    assert rodar_avisos(amb.agente, CFG) == {"resumo": 0}


# ------------------------------------------------------------------ dados e IA
def test_encomenda_em_andamento_impede_exclusao_automatica(p, amb):
    e = pedir(p)
    amb.repo.clientes_em[ANA] = dt(1, 10)
    amb.relogio.momento += timedelta(days=400)
    assert apagar_antigos(amb.agente, 365, 50) == 0
    assert p.apagar_cliente(ANA) == ["encomenda de 1 × Óleo de Argan (Divina)"]
    p.produtos.cancelar(e["id"])
    amb.relogio.momento += timedelta(days=400)
    assert apagar_antigos(amb.agente, 365, 50) == 1
    assert amb.repo.listar_registros("encomendas") == []


def test_gemini_escolhe_so_do_catalogo(p, amb):
    enviados = []
    resposta = {"intencao": "encomendar", "confianca": 0.9, "quantidade": 2}
    resposta["produtos"] = ["oleo_de_argan", "inventado"]

    def tratar(req):
        enviados.append(req.content.decode())
        texto = {"text": json.dumps(resposta)}
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [texto]}}]})

    amb.agente.interp = GeminiInterpretador(
        "chave", "modelo", cliente=httpx.Client(transport=httpx.MockTransport(tratar))
    )
    assert "2 × Óleo de Argan (Divina)" in amb.enviar("me vê dois daquele óleo")
    assert "oleo_de_argan" in enviados[0] and "Maria" not in enviados[0]
    resposta["produtos"] = []
    amb.enviar("quero o óleo da marca Tal", contato=ANA, nome="Ana")
    assert amb.conversa(ANA).estado == "com_humano"
