# Agente de Agendamento do Salão

Clientes marcam, remarcam e cancelam pelo WhatsApp a qualquer hora, e tudo cai direto na agenda do Google do salão.

Este projeto segue Spec-Driven Development: a especificação é a fonte da verdade e o código deriva dela.

## Documentação (SDD)

| Documento | Conteúdo |
|---|---|
| [Constituição](docs/sdd/00-constituicao.md) | Princípios, convenções, definição de pronto |
| [Produto](docs/sdd/01-produto.md) | Problema, objetivos, usuários |
| [Escopo e requisitos](docs/sdd/02-escopo-requisitos.md) | MVP, requisitos funcionais e não funcionais |
| [Domínio](docs/sdd/03-dominio.md) | Entidades, estados, glossário |
| [Arquitetura](docs/sdd/04-arquitetura.md) | Stack e integrações |
| [Qualidade](docs/sdd/05-qualidade.md) | Testes, CI/CD, ambientes |
| [Roadmap](docs/sdd/06-roadmap.md) | Fases, riscos, perguntas em aberto |
| [ADR-0001](docs/sdd/adr/0001-stack-inicial.md) | Stack inicial (proposto) |
| [Pendências](docs/sdd/pendencias.md) | Perguntas do kickoff ainda sem resposta |

## Módulos

- [Configuração do salão](specs/001-configuracao-do-salao/spec.md) — MVP
- [Integração Google Calendar](specs/002-integracao-google-calendar/spec.md) — MVP
- [Integração WhatsApp](specs/003-integracao-whatsapp/spec.md) — MVP
- [Agente de conversa](specs/004-agente-de-conversa/spec.md) — MVP
- [Lembretes](specs/005-lembretes/spec.md) — MVP
- [Atendimento humano](specs/006-atendimento-humano/spec.md) — MVP
- [Painel do salão](specs/007-painel-do-salao/spec.md) — Versão 1.1
- [Relatórios](specs/008-relatorios/spec.md) — Futuro
