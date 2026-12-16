# Plano técnico: Integração Google Calendar

> Plano escrito junto com a spec para não travar o desenvolvimento. Vale depois da aprovação da spec.

## Contexto técnico

- Python 3.12, FastAPI, pacote `agente_salao` em `src/`
- Testes com pytest; lint e formatação com ruff
- Adaptadores externos atrás de interfaces (`Protocol`), com versão falsa para testes
- Biblioteca `google-api-python-client` com credenciais padrão (`google.auth.default`)

## Checagem da constituição

- [x] Nunca marcar mais clientes no mesmo horário do que o serviço permite (padrão: um por vez; atendimento simultâneo só nos serviços em que o dono liberar)
- [x] O Google Calendar é a fonte da verdade da agenda
- [x] O agente nunca confirma nada que não esteja na agenda; na dúvida, passa para um humano
- [x] Dados de clientes protegidos conforme a LGPD

## Modelo de dados

Evento do Calendar = Agendamento. Propriedades privadas: `origem=agente_salao`, `telefone`, `servico_id`, `status`, `lembrete_enviado`.

## Contratos

Interface `Calendario`:
- `ocupados(inicio, fim) -> list[Intervalo]` (FreeBusy)
- `criar(agendamento) -> id_evento`
- `mover(id_evento, inicio, fim)`, `cancelar(id_evento)`
- `agendamentos_do_cliente(telefone)`, `agendamentos_entre(inicio, fim)`
Função pura `horarios_livres(config, servico, ocupados, de, ate) -> list[datetime]`.

## Estratégia de testes

Unitários para `horarios_livres` (o coração da regra de não conflito); integração com `CalendarioFake`; teste manual com a agenda de teste.

## Riscos

- Cota da Calendar API: muito acima do volume do salão.
- Corrida entre duas conversas pelo mesmo horário: nova consulta imediatamente antes de criar, e trava por horário no processo.
