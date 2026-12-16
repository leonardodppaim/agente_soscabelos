# Spec: Integração Google Calendar

- Status: Em revisão (aguardando aprovação do dono do produto)
- Prioridade: MVP
- Depende de: Configuração do salão
- Constituição: [00-constituicao](../../docs/sdd/00-constituicao.md)

## Objetivo

Ler os horários livres e criar, mudar e apagar agendamentos na agenda do Google do salão, que é a fonte da verdade.

## Histórias de usuário

- Como dono do salão, quero que todo agendamento apareça no Google Calendar do salão
- Como dono/profissional, quero editar a agenda manualmente no Google Calendar e o sistema respeitar isso

## Critérios de aceitação

- [ ] Dado um horário dentro do funcionamento e sem eventos, quando o sistema calcula a disponibilidade, então o horário aparece como livre
- [ ] Dado um evento criado manualmente no Calendar, quando o sistema calcula a disponibilidade, então aquele período aparece como ocupado
- [ ] Dado um agendamento confirmado, quando o sistema cria o evento, então o título traz serviço e nome do cliente e o evento guarda telefone, serviço e status de forma privada
- [ ] Dado que o horário foi ocupado entre a oferta e a confirmação, quando o sistema vai criar o evento, então a criação é recusada e o agente oferece outras opções
- [ ] Dado um agendamento existente, quando o cliente cancela, então o evento é apagado da agenda e o cancelamento fica na auditoria
- [ ] Dado um agendamento existente, quando o cliente remarca, então o evento muda de horário só se o novo horário estiver livre

## Entidades envolvidas

Agendamento (ver [domínio](../../docs/sdd/03-dominio.md))

## Regras de negócio aplicáveis

- Um horário só é oferecido se estiver livre no Google Calendar do salão
- A disponibilidade é consultada de novo na hora de confirmar
- O Google Calendar é a fonte da verdade

## Fora de escopo deste módulo

- Sincronização em tempo real por notificações push do Calendar (não é necessária: o sistema consulta a agenda sempre na hora)
- Mais de uma agenda

## Decisões tomadas no detalhamento

Valores padrão propostos pelo dev; todos configuráveis e sujeitos à aprovação desta spec.

- Acesso por conta de serviço do Google com a agenda do salão compartilhada com ela ("Fazer alterações nos eventos"). No Cloud Run, a própria identidade do serviço é usada, sem arquivo de chave
- Qualquer evento da agenda conta como ocupado, inclusive bloqueios e eventos pessoais
- Só os eventos criados pelo sistema (marcados com propriedade privada) podem ser alterados ou cancelados pelo agente

## Checklist de revisão da spec

- [x] Sem detalhes de implementação (o quê e porquê, não o como)
- [x] Todo requisito é testável
- [x] Nenhum [NEEDS CLARIFICATION] restante
- [ ] Aprovada pelo dono do produto
