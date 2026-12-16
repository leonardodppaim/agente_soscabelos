# Spec: Relatórios

- Status: Rascunho
- Prioridade: Futuro
- Depende de: Painel do salão
- Constituição: [00-constituicao](../../docs/sdd/00-constituicao.md)

## Objetivo

Ocupação, faltas e agendamentos por canal.

## Histórias de usuário

- Quero receber no fim do dia a informação de alterações que ocorreram no dia (novos agendamentos, remarcações e cancelamentos). Quero saber também a agenda do dia seguinte.
- Como dono do salão, quero receber no fim do dia pelo WhatsApp as alterações do dia e a agenda do dia seguinte

## Critérios de aceitação

- [ ] Dado o fim do dia, quando o horário do relatório chega, então o dono recebe as mudanças do dia e a agenda de amanhã

## Entidades envolvidas

Agendamento (ver [domínio](../../docs/sdd/03-dominio.md))

## Regras de negócio aplicáveis

- _Ver [02-escopo-requisitos](../../docs/sdd/02-escopo-requisitos.md)_

## Fora de escopo deste módulo

- _A definir_

## Perguntas em aberto

- [NEEDS CLARIFICATION] O relatório diário por WhatsApp entra no MVP?
- [NEEDS CLARIFICATION] Que horas enviar?

## Checklist de revisão da spec

- [ ] Sem detalhes de implementação (o quê e porquê, não o como)
- [ ] Todo requisito é testável
- [ ] Nenhum [NEEDS CLARIFICATION] restante
- [ ] Aprovada pelo dono do produto
