"""Reenvio da Meta: nenhuma mensagem se perde quando a primeira entrega falha."""

import json
import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from agente_salao.app import Dependencias, criar_app
from agente_salao.armazenamento.memoria import RepositorioMemoria
from agente_salao.configuracoes import Configuracoes
from agente_salao.dominio import Lote

from .conftest import CLIENTE, DONO, dt
from .test_conversa_humanizada import Fila
from .test_whatsapp import assinar, payload

AGORA = dt(12, 10)


def falha(*_, **__):
    raise RuntimeError("caiu")


class Webhook:
    def __init__(self, amb, atendente=None):
        cfg = Configuracoes(_env_file=None, whatsapp_app_secret="segredo")
        self.http = TestClient(criar_app(Dependencias(cfg, amb.agente, amb.repo, atendente)))

    def entrega(self, *mensagens, contato=CLIENTE):
        itens = [
            {"from": contato, "id": i, "type": "text", "text": {"body": t}} for i, t in mensagens
        ]
        corpo = json.dumps(payload(itens, [{"wa_id": contato, "profile": {"name": "Maria"}}]))
        cab = {"X-Hub-Signature-256": assinar(corpo.encode())}
        return self.http.post("/webhook/whatsapp", content=corpo.encode(), headers=cab)


@pytest.fixture
def fila(amb):
    return Fila(amb)


# ------------------------------------------------------------------ webhook
@pytest.mark.parametrize("metodo", ["receber", "iniciar_lote", "salvar_lote"])
def test_primeira_entrega_falha_e_a_segunda_e_respondida(amb, monkeypatch, metodo):
    web = Webhook(amb)
    with monkeypatch.context() as m:
        m.setattr(amb.repo, metodo, falha)
        assert web.entrega(("wamid.a/b", "oi")).status_code == 500
    assert amb.canal.enviadas == []
    assert web.entrega(("wamid.a/b", "oi")).json() == {"processadas": 1}
    assert web.entrega(("wamid.a/b", "oi")).json() == {"processadas": 0}
    assert len(amb.canal.textos_para(CLIENTE)) == 1


@pytest.mark.parametrize("metodo", ["receber", "marcar_agendado"])
def test_com_fila_o_reenvio_completa_o_que_faltou(amb, fila, monkeypatch, metodo):
    web = Webhook(amb, fila.at)
    with monkeypatch.context() as m:
        m.setattr(amb.repo, metodo, falha)
        assert web.entrega(("w1", "oi")).status_code == 500
    assert web.entrega(("w1", "oi")).json() == {"processadas": 1}
    agendadas = len(fila.ag.da("responder"))
    assert web.entrega(("w1", "oi")).json() == {"processadas": 0}
    assert len(fila.ag.da("responder")) == agendadas
    for id_lote, _ in fila.ag.da("responder"):
        fila.at.responder(id_lote)
    assert len(amb.canal.textos_para(CLIENTE)) == 1


def test_agendamento_e_resposta_na_hora_falham_e_o_reenvio_responde(amb, fila, monkeypatch):
    web = Webhook(amb, fila.at)
    with monkeypatch.context() as m:
        m.setattr(fila.ag, "agendar", falha)
        m.setattr(amb.canal, "enviar_texto", falha)
        assert web.entrega(("w1", "oi")).status_code == 500
    assert web.entrega(("w1", "oi")).status_code == 200
    fila.responde()
    assert len(amb.canal.textos_para(CLIENTE)) == 1
    assert amb.repo.lotes == {}


def test_lote_esquecido_que_falha_de_novo_e_agendado_no_reenvio(amb, fila, monkeypatch):
    web = Webhook(amb, fila.at)
    web.entrega(("w1", "oi"))
    amb.relogio.momento += timedelta(minutes=5)  # a tarefa se perdeu
    with monkeypatch.context() as m:
        m.setattr(fila.ag, "agendar", falha)
        m.setattr(amb.canal, "enviar_texto", falha)
        assert web.entrega(("w2", "alguém aí?")).status_code == 500
    assert web.entrega(("w2", "alguém aí?")).json() == {"processadas": 1}
    fila.responde()
    assert len(amb.canal.textos_para(CLIENTE)) == 1


def test_falha_em_uma_mensagem_nao_repete_as_outras(amb, monkeypatch):
    web = Webhook(amb)
    original = amb.repo.receber

    def so_a_segunda_falha(id_mensagem, *args):
        return falha() if id_mensagem == "w2" else original(id_mensagem, *args)

    entrega = [("w1", "oi"), ("w2", "quero um corte amanhã às 10h")]
    with monkeypatch.context() as m:
        m.setattr(amb.repo, "receber", so_a_segunda_falha)
        assert web.entrega(*entrega).status_code == 500
    assert len(amb.canal.textos_para(CLIENTE)) == 1
    assert web.entrega(*entrega).json() == {"processadas": 1}
    assert len(amb.canal.textos_para(CLIENTE)) == 2


def test_comando_do_dono_tambem_e_retomado(amb, fila, monkeypatch):
    web = Webhook(amb, fila.at)
    with monkeypatch.context() as m:
        m.setattr(amb.repo, "receber", falha)
        assert web.entrega(("w1", "#ajuda"), contato=DONO).status_code == 500
    for _ in range(2):
        assert web.entrega(("w1", "#ajuda"), contato=DONO).status_code == 200
    assert len(fila.ag.da("responder")) == 1
    fila.responde()
    assert len(amb.canal.textos_para(DONO)) == 1


# ------------------------------------------------------------------ armazenamento
@pytest.fixture(params=["memoria", "firestore"])
def repo(request):
    if request.param == "memoria":
        return RepositorioMemoria()
    if not os.environ.get("FIRESTORE_EMULATOR_HOST"):
        pytest.skip("sem emulador do Firestore")
    from agente_salao.armazenamento.firestore import RepositorioFirestore

    return RepositorioFirestore(f"teste-{uuid.uuid4().hex[:8]}")


def lote(id_, texto="oi"):
    quando = (AGORA + timedelta(seconds=30)).isoformat()
    return Lote(id_, CLIENTE, quando, mensagens=[{"texto": texto}])


def test_junta_mensagens_e_ignora_repetida(repo):
    guardado, agendar = repo.receber("m/1", lote("a"), AGORA)
    assert guardado.id == "a" and agendar
    repo.marcar_agendado("a")
    guardado, agendar = repo.receber("m/2", lote("b", "tem?"), AGORA)
    assert guardado.id == "a" and not agendar
    assert repo.receber("m/2", lote("c", "tem?"), AGORA) is None
    assert [m["texto"] for m in repo.obter_lote("a").mensagens] == ["oi", "tem?"]
    assert repo.obter_ultima_mensagem(CLIENTE) == AGORA.isoformat()


def test_repetida_devolve_lote_que_ficou_sem_agendar(repo):
    repo.receber("m1", lote("a"), AGORA)
    guardado, agendar = repo.receber("m1", lote("b"), AGORA)
    assert guardado.id == "a" and agendar and len(guardado.mensagens) == 1
    repo.concluir_lote("a")
    assert repo.receber("m1", lote("c"), AGORA) is None
    repo.marcar_agendado("a")
    assert repo.obter_lote("a") is None, "marcar não recria o lote já respondido"


def test_sem_juntar_nao_entra_no_lote_aberto(repo):
    repo.receber("m1", lote("a"), AGORA)
    guardado, _ = repo.receber("m2", lote("b"), AGORA, juntar=False)
    assert guardado.id == "b" and len(repo.obter_lote("a").mensagens) == 1


def test_marca_antiga_e_apagada_pela_limpeza(repo):
    repo.receber("m1", lote("a"), AGORA)
    repo.concluir_lote("a")
    repo.limpar_processadas(datetime.now(UTC) - timedelta(days=1))
    assert repo.receber("m1", lote("b"), AGORA) is None
    repo.limpar_processadas(datetime.now(UTC) + timedelta(days=1))
    assert repo.receber("m1", lote("b"), AGORA)


def test_entregas_simultaneas_caem_em_um_lote_so(repo):
    ids = ["m0", "m1", "m2", "m2"]

    def chegar(i):
        repo.receber(ids[i], lote(f"l{i}", ids[i]), AGORA)

    with ThreadPoolExecutor(4) as grupo:
        list(grupo.map(chegar, range(4)))
    [unico] = [x for i in range(4) if (x := repo.obter_lote(f"l{i}"))]
    assert sorted(m["texto"] for m in unico.mensagens) == ["m0", "m1", "m2"]
