# Spec: Agente de conversa

- Status: Em revisão (aguardando aprovação do dono do produto)
- Prioridade: MVP
- Depende de: Integração Google Calendar, Integração WhatsApp
- Constituição: [00-constituicao](../../docs/sdd/00-constituicao.md)

## Objetivo

Entender o pedido do cliente e conduzir marcar, remarcar, cancelar e consultar horários, sempre com base na agenda e com confirmação explícita.

## Histórias de usuário

- Como cliente, quero marcar um horário pelo WhatsApp para não precisar ligar
- Como cliente, quero remarcar ou cancelar pelo WhatsApp
- Como cliente, quero perguntar quais horários tenho marcados
- Como dono/profissional, quero marcar ou cancelar um horário para um cliente mandando uma mensagem ao agente

## Critérios de aceitação

- [ ] Dado um cliente que pede um serviço e um dia, quando o agente responde, então oferece até 3 horários livres daquele dia
- [ ] Dado um horário livre, quando o cliente escolhe e confirma, então o evento é criado no Google Calendar e o cliente recebe a confirmação com serviço, data e hora
- [ ] Dado um horário ocupado, quando o cliente pede esse horário, então o agente oferece as alternativas mais próximas
- [ ] Dado um cliente que escolheu um horário, quando ele ainda não confirmou, então nada é criado na agenda
- [ ] Dado um pedido que o agente não entende com segurança duas vezes seguidas, quando ele responde, então passa a conversa para um humano
- [ ] Dado um cliente com agendamento, quando pede para cancelar com mais de 2 horas de antecedência, então o agente confirma e cancela
- [ ] Dado um cliente com agendamento, quando pede para cancelar com menos de 2 horas, então o agente passa para um humano
- [ ] Dado uma mensagem do telefone do dono no formato "#marcar <telefone> <nome>: <pedido>", quando chega, então o agente conduz a marcação em nome daquele cliente e responde ao dono
- [ ] Dado qualquer mensagem, quando o agente consulta o modelo de IA, então nome e telefone do cliente não são enviados ao modelo

## Entidades envolvidas

Conversa, Cliente, Agendamento, Serviço (ver [domínio](../../docs/sdd/03-dominio.md))

## Regras de negócio aplicáveis

- O agente nunca confirma nada que não esteja na agenda
- Confirmação explícita do cliente antes de criar, mover ou cancelar
- Cancelamento pelo agente até 2 horas antes; depois disso, humano
- Telefone e nome do cliente não vão para o modelo de IA

## Fora de escopo deste módulo

- Pagamento ou sinal
- Lista de espera (depois do MVP)
- Conversa sobre preços além do cadastrado (dúvidas sobre o que está cadastrado: ver [spec 011](../011-duvidas-sobre-servicos/spec.md))

## Decisões tomadas no detalhamento

Valores padrão propostos pelo dev; todos configuráveis e sujeitos à aprovação desta spec.

- O modelo de IA só interpreta a mensagem (intenção, serviço, data, hora). Quem decide e consulta a agenda é o código, com regras fixas
- A conversa expira após 2 horas sem resposta e recomeça do zero
- Nome do cliente: o agente pergunta na primeira marcação e guarda (ver [spec 010](../010-nome-da-cliente/spec.md)); sem nome informado, usa o do perfil do WhatsApp ou "Cliente" e o telefone
- Camada gratuita do Gemini: com algumas centenas de conversas por mês, o uso fica muito abaixo dos limites diários

## Checklist de revisão da spec

- [x] Sem detalhes de implementação (o quê e porquê, não o como)
- [x] Todo requisito é testável
- [x] Nenhum [NEEDS CLARIFICATION] restante
- [ ] Aprovada pelo dono do produto
