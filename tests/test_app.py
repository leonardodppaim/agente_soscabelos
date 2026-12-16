import json

from fastapi.testclient import TestClient

from agente_salao.app import Dependencias, criar_app
from agente_salao.configuracoes import Configuracoes

from .conftest import CLIENTE
from .test_whatsapp import assinar, payload


def cliente_http(amb):
    cfg = Configuracoes(
        whatsapp_app_secret="segredo", whatsapp_verify_token="verif", tarefa_token="tarefa"
    )
    return TestClient(criar_app(Dependencias(cfg, amb.agente, amb.repo)))


def corpo_msg(texto="oi", id_="wamid.1"):
    return json.dumps(
        payload(
            [{"from": CLIENTE, "id": id_, "type": "text", "text": {"body": texto}}],
            [{"wa_id": CLIENTE, "profile": {"name": "Maria"}}],
        )
    ).encode()


def test_saude(amb):
    assert cliente_http(amb).get("/saude").json() == {"status": "ok"}


def test_verificacao_do_webhook(amb):
    http = cliente_http(amb)
    ok = http.get(
        "/webhook/whatsapp",
        params={"hub.mode": "subscribe", "hub.verify_token": "verif", "hub.challenge": "123"},
    )
    assert ok.status_code == 200 and ok.text == "123"
    ruim = http.get(
        "/webhook/whatsapp",
        params={"hub.mode": "subscribe", "hub.verify_token": "x", "hub.challenge": "1"},
    )
    assert ruim.status_code == 403


def test_assinatura_invalida_e_recusada(amb):
    corpo = corpo_msg()
    r = cliente_http(amb).post(
        "/webhook/whatsapp",
        content=corpo,
        headers={"X-Hub-Signature-256": assinar(corpo, "errado")},
    )
    assert r.status_code == 401
    assert amb.canal.enviadas == []


def test_mensagem_valida_processada_uma_vez(amb):
    http = cliente_http(amb)
    corpo = corpo_msg("oi")
    cab = {"X-Hub-Signature-256": assinar(corpo)}
    assert http.post("/webhook/whatsapp", content=corpo, headers=cab).json() == {"processadas": 1}
    assert http.post("/webhook/whatsapp", content=corpo, headers=cab).json() == {"processadas": 0}
    assert len(amb.canal.textos_para(CLIENTE)) == 1


def test_tarefa_de_lembretes_exige_token(amb):
    http = cliente_http(amb)
    assert http.post("/tarefas/lembretes").status_code == 401
    r = http.post("/tarefas/lembretes", headers={"X-Tarefa-Token": "tarefa"})
    assert r.json() == {"enviados": 0}


def test_politica_de_privacidade_publica(amb):
    http = cliente_http(amb)
    for caminho in ("/privacidade", "/exclusao-de-dados"):
        r = http.get(caminho)
        assert r.status_code == 200 and "text/html" in r.headers["content-type"]
        assert "Política de privacidade — Salão de exemplo" in r.text
        assert "LGPD" in r.text and 'id="exclusao"' in r.text
        assert amb.config.telefone_dono not in r.text
