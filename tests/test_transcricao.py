import base64
import json

import httpx

from agente_salao.transcricao.google import TranscritorGoogle


def _transcritor(tratar):
    return TranscritorGoogle(
        "proj", cliente=httpx.Client(transport=httpx.MockTransport(tratar)), token="tk"
    )


def test_envia_audio_em_portugues_e_junta_resultados():
    pedidos = []

    def tratar(req: httpx.Request) -> httpx.Response:
        pedidos.append(req)
        return httpx.Response(
            200,
            json={
                "results": [
                    {"alternatives": [{"transcript": "quero um corte", "confidence": 0.92}]},
                    {"alternatives": [{"transcript": " amanhã às dez ", "confidence": 0.81}]},
                    {"alternatives": []},
                ]
            },
        )

    t = _transcritor(tratar).transcrever(b"ogg")
    assert t.texto == "quero um corte amanhã às dez" and t.confianca == 0.81
    [req] = pedidos
    assert req.url.path == "/v2/projects/proj/locations/global/recognizers/_:recognize"
    assert req.headers["Authorization"] == "Bearer tk"
    corpo = json.loads(req.content)
    assert corpo["config"]["languageCodes"] == ["pt-BR"]
    assert base64.b64decode(corpo["content"]) == b"ogg"


def test_confianca_zero_significa_nao_informada():
    def tratar(req):
        return httpx.Response(200, json={"results": [{"alternatives": [{"transcript": "oi"}]}]})

    assert _transcritor(tratar).transcrever(b"x").confianca is None


def test_sem_fala_devolve_texto_vazio():
    assert _transcritor(lambda r: httpx.Response(200, json={})).transcrever(b"x").texto == ""


def test_erro_do_servico_devolve_none():
    assert _transcritor(lambda r: httpx.Response(400, json={"error": {}})).transcrever(b"x") is None


def test_falha_de_rede_devolve_none():
    def tratar(req):
        raise httpx.ConnectError("sem rede")

    assert _transcritor(tratar).transcrever(b"x") is None
