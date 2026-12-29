"""Testes de aceitação da spec 009 — Simulador web."""

import re

from fastapi.testclient import TestClient

from agente_salao.app import Dependencias, criar_app
from agente_salao.configuracoes import Configuracoes
from agente_salao.dominio import NovoAgendamento

from .conftest import CLIENTE, dt

CHAVE = "chave-de-teste"
H = {"X-Simulador-Chave": CHAVE}


def http(amb, chave=CHAVE, ambiente="teste"):
    cfg = Configuracoes(ambiente=ambiente, simulador_chave=chave)
    return TestClient(criar_app(Dependencias(cfg, amb.agente, amb.repo)))


def nova_sessao(c):
    r = c.post("/simulador/api/sessao", headers=H)
    assert r.status_code == 200, r.text
    return r.json()


def falar(c, s, contato, texto):
    r = c.post(
        "/simulador/api/mensagem",
        headers=H,
        json={"sessao": s["sessao"], "contato": contato, "texto": texto},
    )
    assert r.status_code == 200, r.text
    return r.json()["saidas"]


def tel(s, nome):
    return next(c["tel"] for c in s["clientes"] if c["nome"].startswith(nome))


def eventos_de(amb, telefones):
    return [e for e in amb.cal.eventos.values() if e.telefone in telefones]


def telefones(s):
    return {c["tel"] for c in s["clientes"]} | {s["dono"]}


# ---------------------------------------------------------------- acesso
def test_desligado_sem_chave(amb):
    c = http(amb, chave="")
    assert c.get("/simulador").status_code == 404
    assert c.post("/simulador/api/sessao", headers={"X-Simulador-Chave": "x"}).status_code == 404


def test_desligado_em_producao(amb):
    c = http(amb, ambiente="producao")
    assert c.get("/simulador", params={"chave": CHAVE}).status_code == 404
    assert c.post("/simulador/api/sessao", headers=H).status_code == 404


def test_chave_errada_ou_ausente(amb):
    c = http(amb)
    assert c.post("/simulador/api/sessao").status_code == 401
    assert (
        c.post("/simulador/api/sessao", headers={"X-Simulador-Chave": "errada"}).status_code == 401
    )
    assert c.get("/simulador", params={"chave": "errada"}).status_code == 401
    pagina = c.get("/simulador", params={"chave": CHAVE})
    assert pagina.status_code == 200 and "Simulador do agente" in pagina.text


# ---------------------------------------------------------------- sessão
def test_sessao_propria_com_numeros_ficticios(amb):
    c = http(amb)
    a, b = nova_sessao(c), nova_sessao(c)
    assert len(a["clientes"]) == 5
    for t in telefones(a) | telefones(b):
        assert re.fullmatch(r"999\d{7}", t)
    assert not telefones(a) & telefones(b)


def test_sessao_nova_ja_tem_tres_horarios(amb):
    s = nova_sessao(http(amb))
    marcados = eventos_de(amb, telefones(s))
    assert len(marcados) == 3
    assert {e.nome_cliente for e in marcados} == {"Ana Lima", "Juliana Costa", "Carla Mendes"}


def test_sessao_desconhecida(amb):
    c = http(amb)
    r = c.post(
        "/simulador/api/mensagem", headers=H, json={"sessao": "1", "contato": "9", "texto": "oi"}
    )
    assert r.status_code == 410


# ---------------------------------------------------------------- conversa
def test_marcacao_vai_para_a_agenda_sem_whatsapp(amb):
    c = http(amb)
    s = nova_sessao(c)
    maria = tel(s, "Maria")
    falar(c, s, maria, "quero um corte amanhã à tarde")
    assert "como você se chama" in falar(c, s, maria, "1")[-1]["texto"]  # cliente nova
    falar(c, s, maria, "Maria Souza")
    saidas = falar(c, s, maria, "sim")
    assert "Prontinho!" in saidas[-1]["texto"] and saidas[-1]["para"] == maria
    assert [e.nome_cliente for e in eventos_de(amb, {maria})] == ["Maria Souza"]
    assert amb.canal.enviadas == [] and amb.canal.modelos == []


def test_eventos_de_outros_contam_como_ocupados(amb):
    amb.cal.adicionar_evento_manual(dt(13, 13), dt(13, 19), "Folga")
    c = http(amb)
    s = nova_sessao(c)
    saidas = falar(c, s, tel(s, "Maria"), "quero um corte amanhã à tarde")
    assert "Não tenho horários livres" in saidas[-1]["texto"]


def test_lembretes_so_da_sessao(amb):
    servico = amb.config.servico("corte")
    real = amb.cal.criar(
        NovoAgendamento(dt(13, 9), dt(13, 9, 45), CLIENTE, "Cliente real", servico)
    )
    c = http(amb)
    s = nova_sessao(c)
    r = c.post("/simulador/api/lembretes", headers=H, json={"sessao": s["sessao"]}).json()
    assert r["total"] >= 1
    assert {o["para"] for o in r["saidas"]} <= telefones(s)
    assert all(o["tipo"] == "modelo" for o in r["saidas"])
    assert not amb.cal.obter(real.id_evento).lembrete_enviado
    assert amb.canal.modelos == []
    resposta = falar(c, s, tel(s, "Ana"), "sim")
    assert "Obrigado por confirmar" in resposta[-1]["texto"]


def test_atendimento_humano_avisa_o_dono_ficticio(amb):
    c = http(amb)
    s = nova_sessao(c)
    saidas = falar(c, s, tel(s, "Fernanda"), "quero falar com uma pessoa")
    assert any(o["para"] == s["dono"] for o in saidas)
    assert amb.canal.enviadas == []


def test_comando_do_dono_nao_muda_o_agente_real(amb):
    c = http(amb)
    s = nova_sessao(c)
    saidas = falar(c, s, s["dono"], "#simultaneo coloracao 2")
    assert "até 2" in saidas[-1]["texto"]
    assert amb.agente.config.servico("coloracao").max_simultaneos == 1
    assert amb.repo.configuracao is None


def test_agenda_marca_o_que_e_da_sessao(amb):
    amb.cal.adicionar_evento_manual(dt(13, 9), dt(13, 9, 30), "Dona Fulana")
    c = http(amb)
    s = nova_sessao(c)
    r = c.get("/simulador/api/agenda", headers=H, params={"sessao": s["sessao"]}).json()
    tipos = {e["tipo"] for e in r["eventos"]}
    assert tipos == {"sessao", "agenda"}
    assert "Dona Fulana" not in str(r)
    assert set(r["estados"]) == telefones(s)


# ---------------------------------------------------------------- limpeza
def test_recomecar(amb):
    c = http(amb)
    s = nova_sessao(c)
    maria = tel(s, "Maria")
    falar(c, s, maria, "quero um corte amanhã à tarde")
    falar(c, s, maria, "1")
    falar(c, s, maria, "Maria")
    falar(c, s, maria, "sim")
    assert len(eventos_de(amb, telefones(s))) == 4
    r = c.post("/simulador/api/recomecar", headers=H, json={"sessao": s["sessao"]})
    assert r.status_code == 200
    assert len(eventos_de(amb, telefones(s))) == 3
    assert not eventos_de(amb, {maria})
    assert "Olá" in falar(c, s, maria, "oi")[-1]["texto"]


def test_sessao_nova_remove_eventos_de_sessoes_que_sumiram(amb):
    antiga = nova_sessao(http(amb))
    assert eventos_de(amb, telefones(antiga))
    reiniciado = http(amb)  # serviço reiniciado: sessões em memória se perdem
    nova = nova_sessao(reiniciado)
    assert not eventos_de(amb, telefones(antiga))
    assert len(eventos_de(amb, telefones(nova))) == 3


def test_clientes_com_horario_ja_tem_nome_guardado(amb):
    c = http(amb)
    s = nova_sessao(c)
    ana = tel(s, "Ana")
    falar(c, s, ana, "quero uma escova sexta de manhã")
    saidas = falar(c, s, ana, "1")
    assert "Posso marcar Escova" in saidas[-1]["texto"]
