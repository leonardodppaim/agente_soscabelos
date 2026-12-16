# Spec: Configuração do salão

- Status: Rascunho
- Prioridade: MVP
- Depende de: —
- Constituição: [00-constituicao](../../docs/sdd/00-constituicao.md)

## Objetivo

Cadastro dos serviços, durações, horário de funcionamento, folgas e regras do salão (um único profissional).

## Histórias de usuário

- Como dono do salão, quero cadastrar serviços e durações para que o agente ofereça só o que o salão faz
- Como dono do salão, quero definir horário de funcionamento, folgas e bloqueios

## Critérios de aceitação

- [ ] Dado um serviço com duração de 60 minutos, quando ele é cadastrado, então o agente passa a oferecer blocos de 60 minutos para esse serviço
- [ ] Dado o salão fechado na segunda, quando um cliente pede segunda, então o agente oferece outro dia

## Entidades envolvidas

Serviço, Configuração do salão (ver [domínio](../../docs/sdd/03-dominio.md))

## Regras de negócio aplicáveis

- Respeitar o horário de funcionamento e as folgas
- A duração do evento é a duração do serviço

## Fora de escopo deste módulo

- _A definir_

## Perguntas em aberto

- [NEEDS CLARIFICATION] Por qual meio o dono altera a configuração no MVP (mensagem no WhatsApp ou arquivo inicial)?

## Checklist de revisão da spec

- [ ] Sem detalhes de implementação (o quê e porquê, não o como)
- [ ] Todo requisito é testável
- [ ] Nenhum [NEEDS CLARIFICATION] restante
- [ ] Aprovada pelo dono do produto
