"""Testes de aceitação da spec 007 — Painel do salão."""

import re
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from agente_salao.app import Dependencias, criar_app
from agente_salao.configuracoes import Configuracoes

from .conftest import CLIENTE, DONO, dt

API = "/painel/api"
CORTE = {"nome": "Corte", "duracao_min": 45, "preco": 80}


def quebra(*_):
    raise RuntimeError("fora do ar")


@pytest.fixture
def http(amb):
    amb.agente.url_painel = "https://salao.test"
    cfg = Configuracoes(_env_file=None, tarefa_token="t")
    c = TestClient(
        criar_app(Dependencias(cfg, amb.agente, amb.repo)),
        base_url="https://salao.test",
        headers={"X-Painel": "1"},
    )
    c.app_amb = amb
    return c


def codigo(amb):
    link = amb.enviar("#painel", contato=DONO)
    return re.search(r"https://salao\.test/painel#entrar=(\S+)", link)[1]


@pytest.fixture
def dono(http, amb):
    assert http.post(f"{API}/entrar", json={"codigo": codigo(amb)}).status_code == 200
    amb.canal.enviadas.clear()
    return http


def marcar(
    dono, inicio="2027-01-13T10:00", servico="corte", telefone="11 98888-7777", nome="Maria"
):
    corpo = {"telefone": telefone, "nome": nome, "servico": servico, "inicio": inicio}
    return dono.post(f"{API}/agendamentos", json=corpo)


def agenda(dono, dia="2027-01-13"):
    return dono.get(f"{API}/agenda", params={"dia": dia}).json()


# ------------------------------------------------------------------ entrada
def test_link_vale_uma_vez_e_sessao_30_dias(http, amb):
    c = codigo(amb)
    assert c not in repr(amb.repo.acessos), "só o resumo do código é guardado"
    r = http.post(f"{API}/entrar", json={"codigo": c})
    cookie = r.headers["set-cookie"].lower()
    assert all(p in cookie for p in ("httponly", "secure", "samesite=strict", "path=/painel"))
    assert http.get(f"{API}/salao").status_code == 200
    amb.relogio.momento += timedelta(days=29)
    assert http.get(f"{API}/salao").status_code == 200
    assert http.post(f"{API}/entrar", json={"codigo": c}).status_code == 401
    amb.relogio.momento += timedelta(days=2)
    assert http.get(f"{API}/salao").status_code == 401


def test_link_vence_em_10_minutos(http, amb):
    c = codigo(amb)
    amb.relogio.momento += timedelta(minutes=11)
    assert http.post(f"{API}/entrar", json={"codigo": c}).status_code == 401


def test_link_nao_serve_de_sessao(http, amb):
    http.cookies.set("painel", codigo(amb), path="/painel")
    assert http.get(f"{API}/salao").status_code == 401


def test_cliente_nao_recebe_link(http, amb):
    amb.enviar("#painel")
    assert "/painel" not in " ".join(amb.canal.textos_para(CLIENTE))
    assert amb.repo.acessos == {}


def test_sair_de_todos(dono):
    antigo = dono.cookies.get("painel")
    assert dono.post(f"{API}/sair-de-todos").status_code == 200
    dono.cookies.set("painel", antigo, path="/painel")
    assert dono.get(f"{API}/salao").status_code == 401


def test_nada_abre_sem_sessao_nem_cabecalho(http, dono):
    caminhos = http.app.openapi()["paths"]
    rotas = [(m, p) for p, ms in caminhos.items() if p.startswith(API) for m in ms]
    assert len(rotas) > 18
    dono.cookies.clear()
    for metodo, rota in rotas:
        if rota.endswith("/entrar"):
            continue
        r = http.request(metodo, re.sub(r"\{.*?\}", "x", rota))
        assert r.status_code == 401, (metodo, rota)
    assert http.get(f"{API}/salao", headers={"X-Painel": "0"}).status_code == 403


def test_pagina_tem_protecoes(http):
    r = http.get("/painel")
    nonce = re.search(r"script-src 'nonce-([^']+)'", r.headers["content-security-policy"])[1]
    assert f'<script nonce="{nonce}">' in r.text and "__NONCE__" not in r.text
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"]


# ------------------------------------------------------------------ agenda
def test_marcar_aparece_na_agenda_e_recebe_lembrete(dono, amb):
    from agente_salao.lembretes import enviar_lembretes

    assert marcar(dono).status_code == 200
    [e] = agenda(dono)
    assert (e["cliente"], e["telefone"], e["servico_nome"]) == ("Maria", CLIENTE, "Corte")
    assert e["inicio"][:16] == "2027-01-13T10:00" and e["editavel"]
    assert enviar_lembretes(amb.agente, "m") == 1


def test_marcar_respeita_o_limite_do_servico(dono, amb):
    assert marcar(dono).status_code == 200
    r = marcar(dono, "2027-01-13T10:15", telefone="11977776666", nome="Ana")
    assert r.status_code == 409 and "ocupado" in r.json()["detail"]
    assert len(amb.cal.eventos) == 1
    assert marcar(dono, "2027-01-11T10:00").json()["detail"] == "Esse horário já passou."
    assert "telefone" in marcar(dono, telefone="123").json()["detail"]


@pytest.mark.parametrize("avisar", [True, False])
def test_remarcar_e_cancelar_perguntam_se_avisam(dono, amb, avisar):
    id_ = marcar(dono).json()["id"]
    amb.repo.registrar_ultima_mensagem(CLIENTE, amb.relogio.agora().isoformat())
    r = dono.put(f"{API}/agendamentos/{id_}", json={"inicio": "2027-01-13T10:15", "avisar": avisar})
    assert r.status_code == 200, "o próprio horário não conta como ocupado"
    r = dono.delete(f"{API}/agendamentos/{id_}", params={"avisar": avisar})
    assert r.json() == {"avisada": True if avisar else None}
    textos = amb.canal.textos_para(CLIENTE)
    if avisar:
        assert "remarcado para" in textos[0] and "10:15" in textos[0]
        assert "cancelado" in textos[1]
    else:
        assert textos == []
    assert amb.cal.eventos == {}


def test_aviso_fora_das_24_horas_usa_modelo_e_falha_aparece(dono, amb, monkeypatch):
    id_ = marcar(dono).json()["id"]
    corpo = {"inicio": "2027-01-14T10:00", "avisar": True}
    assert dono.put(f"{API}/agendamentos/{id_}", json=corpo).json()["avisada"] is True
    [(contato, nome, params)] = amb.canal.modelos
    assert (contato, nome, params[:2]) == (CLIENTE, "aviso_horario", ["Maria", "Corte"])
    monkeypatch.setattr(amb.canal, "enviar_modelo", quebra)
    r = dono.delete(f"{API}/agendamentos/{id_}", params={"avisar": True})
    assert r.json() == {"avisada": False} and amb.cal.eventos == {}


def test_evento_manual_aparece_mas_nao_e_editado(dono, amb):
    ev = amb.cal.adicionar_evento_manual(dt(13, 9), dt(13, 10), "Dentista")
    [e] = agenda(dono)
    assert e["titulo"] == "Dentista" and not e["editavel"]
    r = dono.delete(f"{API}/agendamentos/{ev.id_evento}", params={"avisar": False})
    assert r.status_code == 403 and len(amb.cal.eventos) == 1


def test_agenda_fora_do_ar_mostra_erro(dono, amb, monkeypatch):
    monkeypatch.setattr(amb.cal, "sobrepostos", quebra)
    r = dono.get(f"{API}/agenda", params={"dia": "2027-01-13"})
    assert r.status_code == 502 and "agenda do Google" in r.json()["detail"]
    assert marcar(dono).status_code == 502


def test_horarios_livres(dono):
    marcar(dono)
    livres = dono.get(f"{API}/livres", params={"servico": "corte", "dia": "2027-01-13"}).json()
    assert "10:00" not in livres and "14:00" in livres


@pytest.mark.parametrize("texto", ["sim"])
def test_cliente_nao_confirma_horario_que_o_dono_cancelou(dono, amb, texto):
    from agente_salao.lembretes import enviar_lembretes

    id_ = marcar(dono).json()["id"]
    enviar_lembretes(amb.agente, "m")
    dono.delete(f"{API}/agendamentos/{id_}", params={"avisar": False})
    assert "não está mais na agenda" in amb.enviar(texto)


# ------------------------------------------------------------------ clientes
def test_clientes_busca_historico_e_correcao_do_nome(dono, amb):
    marcar(dono)
    for busca in ("mari", "98888", ""):
        [c] = dono.get(f"{API}/clientes", params={"busca": busca}).json()
        assert c["telefone"] == CLIENTE
    assert dono.get(f"{API}/clientes", params={"busca": "zé"}).json() == []
    assert len(dono.get(f"{API}/clientes/{CLIENTE}").json()["futuros"]) == 1
    amb.relogio.momento += timedelta(days=5)
    assert len(dono.get(f"{API}/clientes/{CLIENTE}").json()["passados"]) == 1
    dono.put(f"{API}/clientes/{CLIENTE}", json={"nome": "Mariana Souza"})
    assert "Mariana!" in amb.enviar("oi")


def test_convites_guardam_escolha_e_data(dono, amb):
    nova = {"nome": "Ana", "telefone": "11 97777-6666"}
    c = dono.post(f"{API}/clientes", json=nova).json()
    assert c["convites"] is None and c["convites_em"] is None
    assert dono.post(f"{API}/clientes", json=nova).status_code == 409
    tel = c["telefone"]
    c = dono.put(f"{API}/clientes/{tel}", json={"nome": "Ana", "convites": True}).json()
    assert c["convites"] is True and c["convites_em"].startswith("2027-01-12")
    amb.relogio.momento += timedelta(days=1)
    c = dono.put(f"{API}/clientes/{tel}", json={"nome": "Ana Lima", "convites": True}).json()
    assert c["convites_em"].startswith("2027-01-12"), "a data é a da resposta"


def test_apagar_dados_segue_a_spec_014(dono, amb):
    id_ = marcar(dono).json()["id"]
    r = dono.delete(f"{API}/clientes/{CLIENTE}")
    assert r.status_code == 409 and "Cancele antes" in r.json()["detail"]
    dono.delete(f"{API}/agendamentos/{id_}", params={"avisar": False})
    assert dono.delete(f"{API}/clientes/{CLIENTE}").status_code == 200
    assert CLIENTE not in repr([amb.repo.clientes, amb.repo.auditoria, amb.repo.convites])


# ------------------------------------------------------------------ cadastro
def test_preco_novo_vale_na_proxima_resposta(dono, amb):
    r = dono.put(f"{API}/servicos/corte", json={**CORTE, "preco": 123.5})
    assert r.status_code == 200
    assert "123,50" in amb.enviar("quanto custa o corte?")
    assert amb.repo.configuracao.servico("corte").preco == 123.5
    assert "123.5" in amb.repo.auditoria[-1]["item"]


def test_novo_servico_e_nome_repetido(dono, amb):
    r = dono.post(f"{API}/servicos", json={"nome": "Hidratação Profunda", "duracao_min": 40})
    assert r.json() == {"id": "hidratacao_profunda"}
    assert "Hidratação Profunda" in amb.enviar("quero hidratação profunda amanhã")
    assert dono.post(f"{API}/servicos", json=CORTE).status_code == 409


def test_tirar_servico_avisa_dos_horarios(dono, amb):
    marcar(dono)
    assert dono.delete(f"{API}/servicos/corte").json() == {"tirado": False, "futuros": 1}
    assert amb.agente.config.servico("corte")
    dono.delete(f"{API}/servicos/corte", params={"confirmado": True})
    assert amb.agente.config.servico("corte") is None and len(amb.cal.eventos) == 1
    assert "13 de janeiro" in amb.enviar("quando é meu horário?")


def test_horario_de_atendimento(dono, amb):
    novo = {"quarta": [{"inicio": "14:00", "fim": "16:00"}, {"inicio": "09:00", "fim": "10:00"}]}
    assert dono.put(f"{API}/horarios", json=novo).status_code == 200
    livres = dono.get(f"{API}/livres", params={"servico": "corte", "dia": "2027-01-13"}).json()
    assert livres[0] == "09:00" and livres[-1] == "15:15" and "11:00" not in livres
    antes = amb.agente.config
    for ruim in (
        {"quarta": [{"inicio": "09:00", "fim": "12:00"}, {"inicio": "11:00", "fim": "13:00"}]},
        {"quarta": [{"inicio": "18:00", "fim": "09:00"}]},
        {},
    ):
        assert dono.put(f"{API}/horarios", json=ruim).status_code in (400, 422)
    assert amb.agente.config is antes


def test_perguntas_frequentes(dono, amb):
    p = {"tema": "Wi-Fi", "resposta": "A senha é salao123.", "palavras": ["wifi", "internet"]}
    id_ = dono.post(f"{API}/perguntas", json=p).json()["id"]
    assert "salao123" in amb.enviar("tem wifi?")
    dono.put(f"{API}/perguntas/{id_}", json={**p, "resposta": "Peça na recepção."})
    assert "Peça na recepção" in amb.enviar("tem wifi?")
    dono.delete(f"{API}/perguntas/{id_}")
    assert "Peça na recepção" not in amb.enviar("tem wifi?")


@pytest.mark.parametrize(
    ("dados", "erro"),
    [({"duracao_min": 0}, "a duração"), ({"preco": -1}, "o preço"), ({"nome": "  "}, "o nome")],
)
def test_valor_invalido_nao_muda_nada(dono, amb, dados, erro):
    antes = amb.agente.config
    r = dono.put(f"{API}/servicos/corte", json={**CORTE, **dados})
    assert r.status_code == 422 and erro in r.json()["detail"]
    assert amb.agente.config is antes


# ------------------------------------------------------------------ conversas
def test_conversas_esperando_e_devolver(dono, amb):
    amb.enviar("quero falar com um atendente")
    amb.relogio.momento += timedelta(minutes=30)
    amb.enviar("oi?")
    [c] = dono.get(f"{API}/conversas").json()
    assert c["nome"] == "Maria Souza" and c["telefone"] == CLIENTE and "pessoa" in c["motivo"]
    assert c["desde"].startswith("2027-01-12T10:00"), "conta desde que passou para o dono"
    assert dono.post(f"{API}/conversas/{CLIENTE}/devolver").status_code == 200
    assert dono.get(f"{API}/conversas").json() == []
    assert "Olá, Maria!" in amb.enviar("oi")
    assert dono.post(f"{API}/conversas/{CLIENTE}/devolver").status_code == 404
