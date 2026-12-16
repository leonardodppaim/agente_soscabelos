# Spec: Lembretes

- Status: Em revisão (aguardando aprovação do dono do produto)
- Prioridade: MVP
- Depende de: Agente de conversa
- Constituição: [00-constituicao](../../docs/sdd/00-constituicao.md)

## Objetivo

Enviar um lembrete antes de cada horário e tratar a resposta do cliente (confirmar, cancelar ou remarcar).

## Histórias de usuário

- Como cliente, quero receber um lembrete antes do horário
- Como dono do salão, quero menos faltas

## Critérios de aceitação

- [ ] Dado um agendamento criado pelo sistema que começa daqui a 24 horas, quando a rotina de lembretes roda, então o cliente recebe o modelo de lembrete
- [ ] Dado um lembrete já enviado, quando a rotina roda de novo, então não envia outro
- [ ] Dado um evento criado manualmente sem telefone de cliente, quando a rotina roda, então nada é enviado
- [ ] Dado um lembrete enviado, quando o cliente responde que não vai, então o agente oferece remarcar ou cancela após confirmação
- [ ] Dado um lembrete enviado, quando o cliente responde que vai, então o agendamento fica como confirmado

## Entidades envolvidas

Agendamento (ver [domínio](../../docs/sdd/03-dominio.md))

## Regras de negócio aplicáveis

- Lembrete enviado 24 horas antes (configurável)
- Uma única vez por agendamento

## Fora de escopo deste módulo

- Segundo lembrete no dia
- Marcar falta automaticamente

## Decisões tomadas no detalhamento

Valores padrão propostos pelo dev; todos configuráveis e sujeitos à aprovação desta spec.

- A rotina roda a cada hora (Cloud Scheduler) e envia para os horários que começam entre 23 e 25 horas depois, ainda sem lembrete
- Agendamentos marcados com menos de 24 horas de antecedência não recebem lembrete

## Checklist de revisão da spec

- [x] Sem detalhes de implementação (o quê e porquê, não o como)
- [x] Todo requisito é testável
- [x] Nenhum [NEEDS CLARIFICATION] restante
- [ ] Aprovada pelo dono do produto
