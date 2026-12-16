from agente_salao.calendario.google import GoogleCalendario
from agente_salao.dominio import NovoAgendamento, Servico

from .conftest import dt


class Chamada:
    def __init__(self, resultado):
        self.resultado = resultado

    def execute(self):
        return self.resultado


class ApiFalsa:
    def __init__(self):
        self.pedidos = []

    def freebusy(self):
        return self

    def events(self):
        return self

    def query(self, body):
        self.pedidos.append(("freebusy", body))
        return Chamada(
            {
                "calendars": {
                    "cal": {
                        "busy": [{"start": "2027-01-13T13:00:00Z", "end": "2027-01-13T14:00:00Z"}]
                    }
                }
            }
        )

    def insert(self, calendarId, body):
        self.pedidos.append(("insert", body))
        return Chamada({"id": "ev1", **body})


def test_ocupados_e_criacao():
    api = ApiFalsa()
    cal = GoogleCalendario("cal", servico=api)
    [(ini, fim)] = cal.ocupados(dt(13, 0), dt(14, 0))
    assert ini == dt(13, 10) and fim == dt(13, 11)  # 13h UTC = 10h em Brasília
    corte = Servico(id="corte", nome="Corte", duracao_min=45)
    ag = cal.criar(NovoAgendamento(dt(13, 10), dt(13, 10, 45), "5511988887777", "Maria", corte))
    corpo = api.pedidos[-1][1]
    assert corpo["summary"] == "Corte — Maria"
    assert corpo["extendedProperties"]["private"]["origem"] == "agente_salao"
    assert ag.criado_pelo_agente and ag.telefone == "5511988887777" and ag.inicio == dt(13, 10)
