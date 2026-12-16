# Spec: Agente de conversa

- Status: Rascunho
- Prioridade: MVP
- Depende de: Integração Google Calendar, Integração WhatsApp
- Constituição: [00-constituicao](../../docs/sdd/00-constituicao.md)

## Objetivo

Entender o pedido do cliente e conduzir marcar, remarcar, cancelar e consultar.

## Histórias de usuário

- Como cliente, quero marcar um horário pelo WhatsApp para não precisar ligar
- Como cliente, quero remarcar ou cancelar pelo WhatsApp
- Como dono/profissional, quero mandar uma mensagem para o agente pedindo para marcar ou cancelar um horário de um cliente, e o agente me reconhecer pelo meu telefone

## Critérios de aceitação

- [ ] Dado um horário livre, quando o cliente escolhe esse horário, então o evento é criado no Google Calendar e o cliente recebe a confirmação
- [ ] Dado um horário ocupado, quando o cliente pede esse horário, então o agente oferece as alternativas mais próximas
- [ ] Dado um pedido que o agente não entende com segurança, quando ele responde, então passa a conversa para um humano em vez de adivinhar
- [ ] Dado uma mensagem do telefone do dono, quando ele pede para marcar para um cliente, então o agente trata como pedido do salão

## Entidades envolvidas

Conversa, Cliente, Agendamento, Serviço (ver [domínio](../../docs/sdd/03-dominio.md))

## Regras de negócio aplicáveis

- O agente nunca confirma nada que não esteja na agenda
- Confirmação explícita do cliente antes de criar o evento
- Cancelamento com antecedência mínima de X horas (a definir)

## Fora de escopo deste módulo

- _A definir_

## Perguntas em aberto

- [NEEDS CLARIFICATION] Limites diários da camada gratuita do Gemini bastam para o volume do salão?

## Checklist de revisão da spec

- [ ] Sem detalhes de implementação (o quê e porquê, não o como)
- [ ] Todo requisito é testável
- [ ] Nenhum [NEEDS CLARIFICATION] restante
- [ ] Aprovada pelo dono do produto
