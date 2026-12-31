# Plano técnico: Conversa humanizada

## Checagem da constituição

- [x] Nunca marcar mais clientes do que o serviço permite: a checagem na confirmação não muda; uma tentativa refeita reconhece o evento que já criou
- [x] O Google Calendar é a fonte da verdade da agenda
- [x] O agente nunca confirma nada que não esteja na agenda; na dúvida, passa para um humano
- [x] LGPD: o modelo recebe só o texto limpo; a tarefa agendada leva só o id do lote; o lote é apagado depois do envio

## Fluxo da espera (`espera.py`, `tarefas.py`)

1. O webhook guarda, em uma só transação, a mensagem em um lote do contato (`lotes`, com o ponteiro em `filas`), a hora dela e a marca de recebida. Depois agenda no Cloud Tasks a resposta e, na espera longa, o "digitando..." 20 segundos antes. Na espera curta, o "digitando..." sai na hora
2. Mensagens que chegam antes da resposta entram no mesmo lote. Um lote atrasado mais de 60 segundos é agendado de novo
3. `/tarefas/responder/{lote}` processa o lote, guarda as respostas nele e só então envia. Se um envio falhar, devolve 503 e o Cloud Tasks tenta de novo (5 vezes) só o que faltou
4. Se o serviço cair durante o processamento, a tentativa seguinte recomeça da conversa guardada antes dele
5. Na última tentativa com erro de processamento, a conversa passa para uma pessoa
6. Comandos do dono e conversas com humano vão para a fila sem espera
7. Se o agendamento falhar, ou com `AGENDADOR=desligado`, a resposta é na hora
8. O lote guarda se já foi agendado (`agendado`). Se a gravação falhar, ou se o agendamento e a resposta na hora falharem, o webhook devolve 500 e o reenvio da Meta completa o que faltou. A repetição de uma mensagem já tratada é descartada

## Conversa (`agente.py`, `textos.py`, `interpretador.py`)

- `separar_cortesia` reconhece cumprimento, agradecimento, despedida e emoji sem IA; só o resto da mensagem vai para o interpretador
- Novas intenções: `agradecimento`, `despedida`, `identidade`, `fora_de_assunto`, `precisa_de_pessoa` (com `motivo`)
- `Conversa` ganha `fora_assunto` e `despediu`
- Os textos ficam em listas no código, com sorteio

## Aviso ao dono

`ultimas_mensagens` guarda quando o dono escreveu pela última vez. Passadas 23h50, o aviso usa o modelo `aviso_dono`; se a Meta recusar o modelo, tenta como texto.

## Testes

`tests/test_conversa_humanizada.py`, com agendador falso. As transações do Firestore foram conferidas à parte no emulador, com chegadas e respostas simultâneas. `tests/test_reenvio.py` cobre o reenvio da Meta e roda também no emulador, com `FIRESTORE_EMULATOR_HOST` definido.

## Riscos

- Uma resposta pode sair duas vezes se a Meta aceitar o envio, mas a conexão cair antes da confirmação
- O Cloud Tasks pode atrasar alguns segundos
