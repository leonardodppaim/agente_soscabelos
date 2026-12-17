# Plano técnico: Atendimento humano

> Plano escrito junto com a spec para não travar o desenvolvimento. Vale depois da aprovação da spec.

## Contexto técnico

- Python 3.12, FastAPI, pacote `agente_salao` em `src/`
- Testes com pytest; lint e formatação com ruff
- Adaptadores externos atrás de interfaces (`Protocol`), com versão falsa para testes
- Reaproveita `CanalMensagens` e o repositório de conversas

## Checagem da constituição

- [x] Nunca marcar mais clientes no mesmo horário do que o serviço permite (padrão: um por vez; atendimento simultâneo só nos serviços em que o dono liberar)
- [x] O Google Calendar é a fonte da verdade da agenda
- [x] O agente nunca confirma nada que não esteja na agenda; na dúvida, passa para um humano
- [x] Dados de clientes protegidos conforme a LGPD

## Modelo de dados

Campo `estado=com_humano`, `motivo_humano` e `humano_desde` na `Conversa`.

## Contratos

- Função `passar_para_humano(conversa, motivo)`
- Roteador de comandos do dono (mensagens vindas de `telefone_dono`)
- Aviso ao cliente no `#marcar` (pendente de aprovação da spec): `Agente._avisar_cliente` envia o modelo `aviso_agendamento` (configurável em `WHATSAPP_MODELO_AVISO`) com `CanalMensagens.enviar_modelo`. Qualquer exceção do envio é registrada no log e na auditoria (`aviso_cliente_falhou`, sem o texto do erro) e vira a resposta extra ao dono; o agendamento, a confirmação e a limpeza da conversa seguem normalmente

## Estratégia de testes

Testes de aceitação com `CanalFake` para cada comando e para o silêncio do agente.

## Riscos

- Modelo `aviso_agendamento` ainda não aprovado na Meta: o envio falha e o dono é avisado para falar com o cliente por outro meio; nada se perde
- O dono não consegue responder pelo app comum enquanto o número estiver só na API: no MVP ele usa `#responder` do telefone pessoal; avaliar a coexistência da Meta depois.
