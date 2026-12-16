# Plano técnico: Lembretes

> Plano escrito junto com a spec para não travar o desenvolvimento. Vale depois da aprovação da spec.

## Contexto técnico

- Python 3.12, FastAPI, pacote `agente_salao` em `src/`
- Testes com pytest; lint e formatação com ruff
- Adaptadores externos atrás de interfaces (`Protocol`), com versão falsa para testes
- Endpoint chamado pelo Cloud Scheduler com token no cabeçalho `X-Tarefa-Token`

## Checagem da constituição

- [x] Nunca marcar mais clientes no mesmo horário do que o serviço permite (padrão: um por vez; atendimento simultâneo só nos serviços em que o dono liberar)
- [x] O Google Calendar é a fonte da verdade da agenda
- [x] O agente nunca confirma nada que não esteja na agenda; na dúvida, passa para um humano
- [x] Dados de clientes protegidos conforme a LGPD

## Modelo de dados

Usa as propriedades privadas do evento (`lembrete_enviado`, `status`). Ao enviar, a conversa do cliente fica com o agendamento como alvo, para entender "sim" ou "não".

## Contratos

- `POST /tarefas/lembretes` → `{"enviados": n}`

## Estratégia de testes

Testes com relógio controlado, `CalendarioFake` e `CanalFake`.

## Riscos

- Modelo de mensagem não aprovado: a Meta recusa o envio; logar o erro e avisar o dono.
