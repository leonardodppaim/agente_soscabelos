"""Testes de aceitação das specs 013 (arquivos para o dono) e 014 (exclusão de dados)."""

import json
from datetime import timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from agente_salao.agente.agente import CHAMAR_PESSOA
from agente_salao.app import Dependencias, criar_app
from agente_salao.calendario.google import GoogleCalendario
from agente_salao.configuracoes import Configuracoes
from agente_salao.dominio import Lote, MensagemRecebida
from agente_salao.exclusao import apagar_antigos
from agente_salao.whatsapp import extrair_mensagens
from agente_salao.whatsapp.meta import ErroMidiaWhatsApp, MetaCloudAPI

from .conftest import CLIENTE, DONO, dt
from .test_conversa_humanizada import Fila
from .test_google_calendario import ApiFalsa, Chamada


def arquivos(amb):
    return [m["midia_id"] for contato, m in amb.canal.encaminhadas if contato == DONO]


@pytest.fixture
def fila(amb):
    return Fila(amb)


def chega(fila, tipo, midia_id, legenda="", contato=CLIENTE):
    fila.n += 1
    fila.at.receber(
        MensagemRecebida(f"w{fila.n}", contato, legenda, tipo, "Maria", midia_id=midia_id)
    )


def quebra(*_):
    raise RuntimeError("falhou")


# ------------------------------------------------------------------ spec 013
@pytest.mark.parametrize("tipo", ["image", "video", "document"])
def test_foto_com_legenda_vai_ao_dono_e_o_agente_segue(amb, tipo):
    r = amb.enviar("quero um corte assim amanhã às 10h", tipo=tipo, midia_id="f1")
    assert "Posso marcar Corte" in r
    [(contato, m)] = amb.canal.encaminhadas
    assert contato == DONO and m["midia_id"] == "f1"
    for parte in ("Maria Souza", CLIENTE, "quero um corte assim", "Só para você saber"):
        assert parte in m["legenda"]
    amb.enviar("sim")
    assert arquivos(amb) == ["f1"], "não repete na mensagem seguinte"


def test_foto_sem_legenda_passa_a_conversa_e_leva_a_foto(amb):
    assert "Recebi sua foto!" in amb.enviar("", tipo="image", midia_id="f1")
    assert arquivos(amb) == ["f1"]
    assert "Só para você saber" not in amb.canal.encaminhadas[0][1]["legenda"]


def test_audio_so_vai_quando_a_conversa_passa_para_o_dono(amb):
    amb.audio("quero um corte amanhã às 10h")
    amb.audio("sim")
    assert arquivos(amb) == []
    amb.enviar("quero falar com um atendente")
    assert len(arquivos(amb)) == 2, "inclui áudios de antes, mesmo com o horário já marcado"
    textos = amb.canal.textos_para(DONO)
    assert "passou para você" in textos[0] and "quero um corte" in textos[1]
    amb.enviar(f"#devolver {CLIENTE}", contato=DONO)
    amb.enviar("quero falar com um atendente")
    assert len(arquivos(amb)) == 2, "não reenvia os antigos"


def test_conversa_antiga_nao_leva_audios(amb):
    amb.audio("quero um corte amanhã às 10h")
    amb.relogio.momento += timedelta(hours=3)
    amb.enviar("quero falar com um atendente")
    assert arquivos(amb) == []


def test_com_humano_o_arquivo_vai_na_hora(amb):
    amb.enviar("quero falar com um atendente")
    amb.enviar("olha", tipo="image", midia_id="f1")
    amb.audio("me liga")
    assert len(arquivos(amb)) == 2
    assert "me liga" in amb.canal.ultimo_para(DONO)


def test_localizacao_e_contato_viram_texto_para_o_dono(amb):
    def payload(m):
        base = {"id": "w1", "from": CLIENTE}
        valor = {"contacts": [], "messages": [{**base, **m}]}
        return {"entry": [{"changes": [{"value": valor}]}]}

    [m] = extrair_mensagens(
        payload({"type": "location", "location": {"latitude": -23.5, "longitude": -46.6}})
    )
    assert m.texto == "", "não segue para a IA"
    amb.agente.processar(m)
    assert "https://maps.google.com/?q=-23.5,-46.6" in amb.canal.ultimo_para(DONO)
    [m] = extrair_mensagens(
        payload(
            {
                "type": "contacts",
                "contacts": [{"name": {"formatted_name": "Ana"}, "phones": [{"phone": "+55 11"}]}],
            }
        )
    )
    amb.agente.processar(m)
    assert "Ana +55 11" in amb.canal.ultimo_para(DONO)


def test_fora_das_24_horas_espera_o_dono_escrever(amb, fila):
    amb.agente.modelo_aviso = "aviso_dono"
    chega(fila, "image", "f1", "corte assim amanhã às 10h")
    fila.responde()
    assert amb.canal.modelos == [], "foto que o agente resolveu não gera aviso"
    chega(fila, "image", "f2")
    fila.responde()
    [(_, _, params)] = amb.canal.modelos
    assert "responda esta mensagem para receber os arquivos" in params[2]
    assert arquivos(amb) == []
    fila.at.receber(MensagemRecebida("s1", DONO, "", "sticker"))
    fila.responde()
    assert arquivos(amb) == ["f1", "f2"]
    fila.chega("#ajuda", DONO)
    fila.responde()
    assert arquivos(amb) == ["f1", "f2"]


def test_pendente_com_mais_de_7_dias_e_descartado_com_aviso(amb, fila):
    amb.agente.modelo_aviso = "aviso_dono"
    chega(fila, "image", "f1")
    fila.responde()
    amb.relogio.momento += timedelta(days=8)
    fila.chega("#ajuda", DONO)
    fila.responde()
    assert arquivos(amb) == [] and amb.repo.midias_pendentes() == []
    assert "mais de 7 dias" in amb.canal.ultimo_para(DONO)
    assert CLIENTE in amb.canal.ultimo_para(DONO)


def test_falha_no_arquivo_nao_segura_a_cliente_e_vira_texto(amb, fila, monkeypatch):
    monkeypatch.setattr(amb.canal, "encaminhar_midia", quebra)
    chega(fila, "image", "f1")
    with pytest.raises(Exception, match=r"\w+"):
        fila.responde()
    assert "Recebi sua foto!" in amb.canal.ultimo_para(CLIENTE)
    avisos = len(amb.canal.textos_para(DONO))
    fila.responde(ultima=True)
    assert len(amb.canal.textos_para(DONO)) == avisos + 1
    assert "O arquivo não chegou" in amb.canal.ultimo_para(DONO)
    assert CLIENTE in amb.canal.ultimo_para(DONO)


def test_nova_tentativa_envia_so_o_que_falta(amb, fila, monkeypatch):
    original = amb.canal.encaminhar_midia

    def so_a_primeira(contato, midia):
        if midia["midia_id"] == "f2":
            raise RuntimeError
        original(contato, midia)

    chega(fila, "image", "f1")
    chega(fila, "image", "f2")
    monkeypatch.setattr(amb.canal, "encaminhar_midia", so_a_primeira)
    with pytest.raises(Exception, match=r"\w+"):
        fila.responde()
    monkeypatch.setattr(amb.canal, "encaminhar_midia", original)
    fila.responde()
    assert arquivos(amb) == ["f1", "f2"]


def test_encaminhar_no_formato_da_meta():
    pedidos = []

    def tratar(req):
        pedidos.append(req)
        if req.url.path.endswith("/m1"):
            info = {"url": "https://cdn/x", "mime_type": "image/jpeg", "file_size": 3}
            return httpx.Response(200, json=info)
        if req.url.path.endswith("/grande"):
            return httpx.Response(200, json={"url": "https://cdn/x", "file_size": 90 * 1024**2})
        if req.url.host == "cdn":
            return httpx.Response(200, content=b"abc")
        return httpx.Response(200, json={"id": "novo"})

    api = MetaCloudAPI("t", "1", cliente=httpx.Client(transport=httpx.MockTransport(tratar)))
    api.encaminhar_midia(DONO, {"tipo": "image", "midia_id": "m1", "legenda": "x" * 2000})
    assert pedidos[2].url.path.endswith("/1/media") and b"image/jpeg" in pedidos[2].content
    corpo = json.loads(pedidos[3].content)
    assert corpo["image"]["id"] == "novo" and len(corpo["image"]["caption"]) == 1024
    api.encaminhar_midia(DONO, {"tipo": "audio", "midia_id": "m1", "legenda": "x"})
    assert json.loads(pedidos[-1].content)["audio"] == {"id": "novo"}
    with pytest.raises(ErroMidiaWhatsApp):
        api.encaminhar_midia(DONO, {"tipo": "video", "midia_id": "grande"})


# ------------------------------------------------------------------ spec 014
def marcar(amb):
    amb.enviar("corte amanhã às 10h")
    amb.enviar("sim")
    [ag] = amb.cal.eventos.values()
    return ag.id_evento


def sem_rastro(amb):
    repo = amb.repo
    tudo = [repo.conversas, repo.clientes, repo.auditoria, repo.lotes, repo.filas, repo.pendentes]
    tudo += list(amb.cal.eventos.values())
    return CLIENTE not in repr(tudo) and "Maria" not in repr(tudo)


def limpar(amb, maximo=50):
    return apagar_antigos(amb.agente, 365, maximo)


def test_apaga_12_meses_depois_do_atendimento(amb):
    evento = marcar(amb)
    amb.relogio.momento = dt(13, 10) + timedelta(days=364)
    assert limpar(amb) == 0
    amb.relogio.momento = dt(13, 12) + timedelta(days=365)
    assert limpar(amb) == 1
    assert sem_rastro(amb)
    ag = amb.cal.eventos[evento]
    assert (ag.titulo, ag.inicio) == ("Corte", dt(13, 10))
    assert amb.repo.auditoria[-1]["quantidade"] == 1
    assert limpar(amb) == 0
    assert "qual é o seu nome" in amb.enviar("corte amanhã às 10h", nova=True).lower() or (
        amb.conversa().estado == "pedindo_nome"
    )


def test_quem_so_conversou_e_apagado_e_quem_voltou_nao(amb):
    amb.enviar("oi")
    amb.relogio.momento += timedelta(days=300)
    amb.enviar("oi")
    amb.relogio.momento += timedelta(days=300)
    assert limpar(amb) == 0
    amb.relogio.momento += timedelta(days=66)
    assert limpar(amb) == 1 and sem_rastro(amb)


def test_horario_futuro_protege(amb):
    evento = marcar(amb)
    amb.relogio.momento += timedelta(days=500)
    inicio = amb.relogio.momento + timedelta(days=5)
    amb.cal.mover(evento, inicio, inicio + timedelta(hours=1))
    assert limpar(amb) == 0


def test_agenda_fora_do_ar_nao_apaga_ninguem(amb, monkeypatch):
    marcar(amb)
    amb.relogio.momento += timedelta(days=500)
    monkeypatch.setattr(amb.cal, "agendamentos_entre", quebra)
    with pytest.raises(RuntimeError):
        limpar(amb)
    assert CLIENTE in amb.repo.clientes


@pytest.mark.parametrize(("alvo", "metodo"), [("cal", "anonimizar"), ("repo", "apagar_contato")])
def test_falha_no_meio_termina_na_proxima(amb, monkeypatch, alvo, metodo):
    marcar(amb)
    amb.relogio.momento += timedelta(days=500)
    with monkeypatch.context() as m:
        m.setattr(getattr(amb, alvo), metodo, quebra)
        assert limpar(amb) == 0
    assert limpar(amb) == 1 and sem_rastro(amb)


def test_limite_por_dia_para_e_avisa(amb):
    marcar(amb)
    amb.relogio.momento += timedelta(days=500)
    assert limpar(amb, maximo=0) == 0
    assert CLIENTE in amb.repo.clientes
    assert "parou por segurança" in amb.canal.ultimo_para(DONO)


def test_dono_nao_e_apagado(amb):
    amb.enviar("oi", contato=DONO)
    amb.relogio.momento += timedelta(days=500)
    assert limpar(amb) == 0


@pytest.mark.parametrize("texto", ["quero apagar meus dados", "exclua o meu cadastro por favor"])
def test_pedido_da_cliente_vai_para_o_dono(amb, texto):
    assert amb.enviar(texto) == CHAMAR_PESSOA
    assert "#apagar" in amb.canal.ultimo_para(DONO)
    assert CLIENTE in amb.repo.clientes


def test_apagar_pede_confirmacao(amb):
    amb.enviar("oi")
    r = amb.enviar("#apagar (11) 98888-7777", contato=DONO)
    assert "Maria Souza" in r and f"#apagar {CLIENTE} SIM" in r
    assert CLIENTE in amb.repo.clientes
    assert "foram apagados" in amb.enviar(f"#apagar {CLIENTE} SIM", contato=DONO)
    assert sem_rastro(amb)
    assert "Não encontrei" in amb.enviar(f"#apagar {CLIENTE}", contato=DONO)
    assert "Use:" in amb.enviar("#apagar Maria", contato=DONO)
    assert "seu telefone" in amb.enviar(f"#apagar {DONO} sim", contato=DONO)


def test_apagar_recusa_com_horario_futuro(amb):
    marcar(amb)
    r = amb.enviar(f"#apagar {CLIENTE} SIM", contato=DONO)
    assert "tem horário marcado" in r and CLIENTE in amb.repo.clientes


def test_registros_tecnicos_saem_em_30_dias(amb):
    agora = amb.relogio.agora()
    amb.repo.receber("w1", Lote("a", CLIENTE, agora.isoformat()), agora)
    limpar(amb)
    assert len(amb.repo.processadas) == 1
    amb.relogio.momento += timedelta(days=60)
    limpar(amb)
    assert amb.repo.processadas == {}


def test_rota_da_limpeza_exige_token(amb):
    cfg = Configuracoes(_env_file=None, tarefa_token="t")
    http = TestClient(criar_app(Dependencias(cfg, amb.agente, amb.repo)))
    assert http.post("/tarefas/limpeza").status_code == 401
    r = http.post("/tarefas/limpeza", headers={"X-Tarefa-Token": "t"})
    assert r.json() == {"apagados": 0}


def test_google_anonimiza_sem_mexer_no_horario():
    class Api(ApiFalsa):
        def patch(self, calendarId, eventId, body):
            self.pedidos.append((eventId, body))
            return Chamada({})

    api = Api()
    GoogleCalendario("cal", servico=api).anonimizar("ev1", "Corte")
    [(evento, corpo)] = api.pedidos
    assert evento == "ev1" and corpo["summary"] == "Corte" and "start" not in corpo
    assert corpo["extendedProperties"]["private"] == {"telefone": None, "nome_cliente": None}
