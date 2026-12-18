import hashlib
import hmac
import json

import httpx

from agente_salao.whatsapp import assinatura_valida, extrair_mensagens
from agente_salao.whatsapp.meta import MetaCloudAPI, normalizar_celular_br


def assinar(corpo: bytes, segredo: str = "segredo") -> str:
    return "sha256=" + hmac.new(segredo.encode(), corpo, hashlib.sha256).hexdigest()


def payload(mensagens, contatos=None):
    return {
        "object": "whatsapp_business_account",
        "entry": [
            {
                "id": "1",
                "changes": [
                    {
                        "field": "messages",
                        "value": {
                            "messaging_product": "whatsapp",
                            "contacts": contatos or [],
                            "messages": mensagens,
                        },
                    }
                ],
            }
        ],
    }


def test_assinatura():
    corpo = b'{"a":1}'
    assert assinatura_valida(corpo, assinar(corpo), "segredo")
    assert not assinatura_valida(corpo, assinar(corpo, "outro"), "segredo")
    assert not assinatura_valida(corpo, None, "segredo")
    assert not assinatura_valida(corpo, assinar(corpo), "")


def test_extrai_texto_com_nome_do_perfil():
    p = payload(
        [{"from": "5511988887777", "id": "wamid.1", "type": "text", "text": {"body": " Oi "}}],
        [{"wa_id": "5511988887777", "profile": {"name": "Maria"}}],
    )
    [m] = extrair_mensagens(p)
    assert (m.contato, m.texto, m.nome_perfil, m.id) == ("5511988887777", "Oi", "Maria", "wamid.1")


def test_extrai_midia_sem_texto_e_ignora_status():
    p = payload([{"from": "1", "id": "a", "type": "image", "image": {}}])
    p["entry"][0]["changes"].append({"value": {"statuses": [{"id": "x", "status": "read"}]}})
    [m] = extrair_mensagens(p)
    assert m.tipo == "image" and m.texto == ""


def test_extrai_legenda_e_id_da_midia():
    p = payload(
        [
            {"from": "1", "id": "a", "type": "audio", "audio": {"id": "m1", "voice": True}},
            {"from": "1", "id": "b", "type": "image", "image": {"id": "m2", "caption": " oi "}},
            {"from": "1", "id": "c", "type": "sticker", "sticker": {"id": "m3"}},
        ]
    )
    audio, foto, fig = extrair_mensagens(p)
    assert (audio.tipo, audio.texto, audio.midia_id) == ("audio", "", "m1")
    assert (foto.tipo, foto.texto, foto.midia_id) == ("image", "oi", "m2")
    assert (fig.tipo, fig.texto, fig.midia_id) == ("sticker", "", "m3")


def test_baixar_midia():
    pedidos = []

    def tratar(req: httpx.Request) -> httpx.Response:
        pedidos.append(req)
        if req.url.path.endswith("/m1"):
            return httpx.Response(
                200, json={"url": "https://lookaside.fbsbx.com/x", "file_size": 3}
            )
        return httpx.Response(200, content=b"ogg")

    api = MetaCloudAPI(
        "tok",
        "123",
        cliente=httpx.Client(
            transport=httpx.MockTransport(tratar), headers={"Authorization": "Bearer tok"}
        ),
    )
    assert api.baixar_midia("m1") == b"ogg"
    assert str(pedidos[0].url) == "https://graph.facebook.com/v24.0/m1"
    assert all(r.headers["Authorization"] == "Bearer tok" for r in pedidos)


def test_baixar_midia_grande_demais_falha():
    import pytest

    from agente_salao.whatsapp.meta import ErroMidiaWhatsApp

    def tratar(req: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"url": "https://x/y", "file_size": 50 * 1024 * 1024})

    api = MetaCloudAPI("tok", "123", cliente=httpx.Client(transport=httpx.MockTransport(tratar)))
    with pytest.raises(ErroMidiaWhatsApp):
        api.baixar_midia("m1")


def test_usuario_sem_telefone_usa_identificador():
    p = payload([{"from_user_id": "BR.abc", "id": "b", "type": "text", "text": {"body": "oi"}}])
    assert extrair_mensagens(p)[0].contato == "BR.abc"


def test_envio_de_texto_e_modelo():
    pedidos = []

    def tratar(req: httpx.Request) -> httpx.Response:
        pedidos.append(json.loads(req.content))
        return httpx.Response(200, json={"messages": [{"id": "x"}]})

    api = MetaCloudAPI("tok", "123", cliente=httpx.Client(transport=httpx.MockTransport(tratar)))
    api.enviar_texto("5511988887777", "Olá")
    api.enviar_modelo("5511988887777", "lembrete_agendamento", ["Maria", "Corte"])
    assert pedidos[0]["to"] == "5511988887777" and pedidos[0]["text"]["body"] == "Olá"
    assert pedidos[1]["template"]["name"] == "lembrete_agendamento"
    assert pedidos[1]["template"]["components"][0]["parameters"][1]["text"] == "Corte"


def test_celular_brasileiro_sem_nono_digito_recebe_o_9():
    assert normalizar_celular_br("551188887777") == "5511988887777"
    assert normalizar_celular_br("5511988887777") == "5511988887777"
    assert normalizar_celular_br("551133334444") == "551133334444"  # fixo fica igual
    assert normalizar_celular_br("14155550100") == "14155550100"


def test_webhook_entrega_celular_com_nono_digito():
    p = payload(
        [{"from": "551188887777", "id": "c", "type": "text", "text": {"body": "oi"}}],
        [{"wa_id": "551188887777", "profile": {"name": "Maria"}}],
    )
    [m] = extrair_mensagens(p)
    assert m.contato == "5511988887777" and m.nome_perfil == "Maria"


def test_extrai_falha_de_entrega_sem_expor_o_numero():
    from agente_salao.whatsapp import extrair_falhas_de_entrega

    payload = {
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "statuses": [
                                {"status": "delivered", "recipient_id": "5541999990000"},
                                {
                                    "status": "failed",
                                    "recipient_id": "5541999990000",
                                    "errors": [
                                        {
                                            "code": 131026,
                                            "title": "Message undeliverable",
                                            "error_data": {"details": "x"},
                                        }
                                    ],
                                },
                            ]
                        }
                    }
                ]
            }
        ]
    }
    falhas = extrair_falhas_de_entrega(payload)
    from agente_salao.whatsapp import extrair_status_de_entrega

    assert [s["status"] for s in extrair_status_de_entrega(payload)] == ["delivered", "failed"]
    assert falhas == [
        {
            "status": "failed",
            "destino_final": "0000",
            "digitos": 13,
            "erros": [{"codigo": 131026, "titulo": "Message undeliverable", "detalhe": "x"}],
        }
    ]
