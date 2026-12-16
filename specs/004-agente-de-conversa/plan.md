# Plano técnico: Agente de conversa

> Plano escrito junto com a spec para não travar o desenvolvimento. Vale depois da aprovação da spec.

## Contexto técnico

- Python 3.12, FastAPI, pacote `agente_salao` em `src/`
- Testes com pytest; lint e formatação com ruff
- Adaptadores externos atrás de interfaces (`Protocol`), com versão falsa para testes
- Gemini API por REST (`generateContent` com saída JSON estruturada), modelo configurável (padrão `gemini-3.5-flash-lite`)

## Checagem da constituição

- [x] Nunca marcar mais clientes no mesmo horário do que o serviço permite (padrão: um por vez; atendimento simultâneo só nos serviços em que o dono liberar)
- [x] O Google Calendar é a fonte da verdade da agenda
- [x] O agente nunca confirma nada que não esteja na agenda; na dúvida, passa para um humano
- [x] Dados de clientes protegidos conforme a LGPD

## Modelo de dados

`Conversa`: contato, estado (`livre`, `escolhendo_horario`, `confirmando`, `com_humano`), dados do pedido em andamento (serviço, data, opções oferecidas, horário escolhido, agendamento alvo), falhas de entendimento, atualizada_em.
`Interpretacao` (saída do modelo): intencao (`marcar`, `remarcar`, `cancelar`, `consultar`, `confirmar`, `negar`, `escolher_opcao`, `falar_com_humano`, `saudacao`, `outro`), servico, data, hora, periodo, opcao, confianca.

## Contratos

- `Agente.processar(mensagem) -> list[Resposta]`
- Interface `Interpretador`: `interpretar(texto, contexto) -> Interpretacao`; implementações `GeminiInterpretador` e `InterpretadorRegras` (palavras-chave, usado em testes e como reserva se o Gemini falhar)

## Estratégia de testes

Testes de aceitação de ponta a ponta com `CanalFake`, `CalendarioFake` e `InterpretadorRegras`: cada critério acima vira um teste. Teste unitário garantindo que o texto enviado ao modelo não contém o telefone.

## Riscos

- Modelo interpretar data relativa errado: o código resolve "amanhã", "sexta" etc. com a data atual no fuso do salão e sempre repete a data por extenso antes de confirmar.
- Indisponibilidade do Gemini: reserva por regras e, se falhar, humano.
