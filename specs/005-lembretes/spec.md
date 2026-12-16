# Spec: Lembretes

- Status: Rascunho
- Prioridade: MVP
- Depende de: Agente de conversa
- Constituição: [00-constituicao](../../docs/sdd/00-constituicao.md)

## Objetivo

Enviar lembrete antes do horário e registrar confirmação ou pedido de remarcar.

## Histórias de usuário

- Como cliente, quero receber um lembrete antes do horário

## Critérios de aceitação

- [ ] Dado um agendamento confirmado, quando faltar o tempo definido, então o cliente recebe o lembrete por WhatsApp
- [ ] Dado um lembrete enviado, quando o cliente responde que não vai, então o agente oferece remarcar ou cancela

## Entidades envolvidas

Agendamento (ver [domínio](../../docs/sdd/03-dominio.md))

## Regras de negócio aplicáveis

- Lembrete enviado X horas antes (a definir)

## Fora de escopo deste módulo

- _A definir_

## Perguntas em aberto

- [NEEDS CLARIFICATION] Quantas horas antes enviar?
- [NEEDS CLARIFICATION] Faltas são marcadas por quem e quando?

## Checklist de revisão da spec

- [ ] Sem detalhes de implementação (o quê e porquê, não o como)
- [ ] Todo requisito é testável
- [ ] Nenhum [NEEDS CLARIFICATION] restante
- [ ] Aprovada pelo dono do produto
