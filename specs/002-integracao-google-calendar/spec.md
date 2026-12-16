# Spec: Integração Google Calendar

- Status: Rascunho
- Prioridade: MVP
- Depende de: Configuração do salão
- Constituição: [00-constituicao](../../docs/sdd/00-constituicao.md)

## Objetivo

Conectar a conta do salão, ler horários livres e criar, mudar e apagar eventos.

## Histórias de usuário

- Como dono do salão, quero que todo agendamento apareça no Google Calendar do salão
- Como dono/profissional, quero editar a agenda manualmente no Google Calendar e o sistema respeitar isso

## Critérios de aceitação

- [ ] Dado um horário livre na agenda do salão, quando o sistema consulta a disponibilidade, então o horário aparece como livre
- [ ] Dado um evento criado manualmente no Calendar, quando o sistema consulta a disponibilidade, então aquele horário aparece como ocupado
- [ ] Dado um agendamento confirmado, quando o sistema cria o evento, então o evento tem cliente, serviço e status nas propriedades privadas

## Entidades envolvidas

Agendamento (ver [domínio](../../docs/sdd/03-dominio.md))

## Regras de negócio aplicáveis

- Um horário só é oferecido se estiver livre no Google Calendar do salão
- O Google Calendar é a fonte da verdade

## Fora de escopo deste módulo

- _A definir_

## Perguntas em aberto

- [NEEDS CLARIFICATION] Usar notificações push do Calendar no MVP ou consultar na hora?

## Checklist de revisão da spec

- [ ] Sem detalhes de implementação (o quê e porquê, não o como)
- [ ] Todo requisito é testável
- [ ] Nenhum [NEEDS CLARIFICATION] restante
- [ ] Aprovada pelo dono do produto
