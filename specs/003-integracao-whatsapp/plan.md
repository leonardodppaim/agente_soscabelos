# Plano técnico: Integração WhatsApp

> Plano escrito junto com a spec para não travar o desenvolvimento. Vale depois da aprovação da spec.

## Contexto técnico

- Python 3.12, FastAPI, pacote `agente_salao` em `src/`
- Testes com pytest; lint e formatação com ruff
- Adaptadores externos atrás de interfaces (`Protocol`), com versão falsa para testes
- `httpx` para a Graph API (`/v24.0/{phone_number_id}/messages`, versão configurável)
- Mídia recebida: `GET /{versao}/{media_id}` devolve a URL temporária; o arquivo é baixado dessa URL com o mesmo token
- Transcrição: Google Cloud Speech-to-Text v2, reconhecimento síncrono (`recognizers/_:recognize`), modelo `short`, `pt-BR`, decodificação automática (o áudio do WhatsApp é OGG/Opus). Autenticação pela conta de serviço do Cloud Run (`google-auth`), papel `roles/speech.client`

## Checagem da constituição

- [x] Nunca marcar mais clientes no mesmo horário do que o serviço permite (padrão: um por vez; atendimento simultâneo só nos serviços em que o dono liberar)
- [x] O Google Calendar é a fonte da verdade da agenda
- [x] O agente nunca confirma nada que não esteja na agenda; na dúvida, passa para um humano
- [x] Dados de clientes protegidos conforme a LGPD

## Modelo de dados

`MensagemRecebida`: id, contato (telefone ou id de usuário), nome do perfil, texto, tipo, data, id da mídia.
Em foto, vídeo e documento, o texto é a legenda. Em áudio, o texto fica vazio até a transcrição.
Mensagens já recebidas ficam marcadas no Firestore (`mensagens_processadas`) por 30 dias, para evitar duplicidade. A chave é o sha256 do id, que pode conter "/"; o documento guarda o lote em que a mensagem entrou. A marca é gravada na mesma transação da mensagem (ver o [plano 012](../012-conversa-humanizada/plan.md)).

## Contratos

- `GET /webhook/whatsapp`: verificação (`hub.mode`, `hub.verify_token`, `hub.challenge`)
- `POST /webhook/whatsapp`: mensagens recebidas. Se alguma falhar, trata as outras e devolve 500; a Meta reenvia, e só o que faltou é tratado
- Interface `CanalMensagens`: `enviar_texto(contato, texto)`, `enviar_modelo(contato, nome, parametros)`, `baixar_midia(media_id) -> bytes`
- Interface `Transcritor`: `transcrever(audio) -> Transcricao | None` (texto e confiança; `None` quando falha). Implementações: Google, falsa (testes) e desligada (local: todo áudio passa para o dono)
- No agente, antes de interpretar: áudio → baixa e transcreve → segue como texto; sem texto, transcrição ruim ou áudio não entendido → `passar_para_humano` com o motivo e a transcrição

## Estratégia de testes

Unitários da assinatura e do parser do payload (com exemplos reais da documentação); teste do endpoint com `CanalFake`. Reenvio da Meta depois de uma falha em `tests/test_reenvio.py`.
Transcritor Google testado com `httpx.MockTransport`; fluxo do agente com `TranscritorFake`.

## Riscos

- Token temporário do número de teste expira em 24 horas: usar token de usuário do sistema (permanente).
- Camada gratuita do Speech-to-Text é limitada (minutos por mês): conferir o limite vigente e o alerta de orçamento. Se estourar ou falhar, o áudio passa para o dono.
- O webhook espera a transcrição (alguns segundos); a Meta tolera, e mensagens repetidas já são descartadas.
