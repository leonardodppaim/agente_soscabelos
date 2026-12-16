# Plano técnico: Integração WhatsApp

> Plano escrito junto com a spec para não travar o desenvolvimento. Vale depois da aprovação da spec.

## Contexto técnico

- Python 3.12, FastAPI, pacote `agente_salao` em `src/`
- Testes com pytest; lint e formatação com ruff
- Adaptadores externos atrás de interfaces (`Protocol`), com versão falsa para testes
- `httpx` para a Graph API (`/v24.0/{phone_number_id}/messages`, versão configurável)

## Checagem da constituição

- [x] Nunca marcar mais clientes no mesmo horário do que o serviço permite (padrão: um por vez; atendimento simultâneo só nos serviços em que o dono liberar)
- [x] O Google Calendar é a fonte da verdade da agenda
- [x] O agente nunca confirma nada que não esteja na agenda; na dúvida, passa para um humano
- [x] Dados de clientes protegidos conforme a LGPD

## Modelo de dados

`MensagemRecebida`: id, contato (telefone ou id de usuário), nome do perfil, texto, tipo, data.
Ids de mensagens já processadas guardados no Firestore (`mensagens_processadas`) para evitar duplicidade.

## Contratos

- `GET /webhook/whatsapp`: verificação (`hub.mode`, `hub.verify_token`, `hub.challenge`)
- `POST /webhook/whatsapp`: mensagens recebidas
- Interface `CanalMensagens`: `enviar_texto(contato, texto)`, `enviar_modelo(contato, nome, parametros)`

## Estratégia de testes

Unitários da assinatura e do parser do payload (com exemplos reais da documentação); teste do endpoint com `CanalFake`.

## Riscos

- Token temporário do número de teste expira em 24 horas: usar token de usuário do sistema (permanente).
