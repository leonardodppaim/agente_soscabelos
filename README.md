# Agente de Agendamento do Salão

Clientes marcam, remarcam e cancelam pelo WhatsApp a qualquer hora, e tudo cai direto na agenda do Google do salão.

Este projeto segue Spec-Driven Development: a especificação é a fonte da verdade e o código deriva dela.

## Como rodar

```bash
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest                      # testes de aceitação
# com FIRESTORE_EMULATOR_HOST definido, tests/test_reenvio.py roda também no emulador
ruff check src tests        # lint
cp .env.exemplo .env        # adaptadores falsos para rodar local
uvicorn agente_salao.app:app --reload
```

Implantação no Google Cloud e contas necessárias: [docs/implantacao.md](docs/implantacao.md).

Instalação nas contas do cliente (produção): [docs/guia-cliente.md](docs/guia-cliente.md).

## Estrutura

| Pasta | O que tem |
|---|---|
| `src/agente_salao/agente` | Máquina de estados do agente e interpretação (Gemini ou regras) |
| `src/agente_salao/calendario` | Google Calendar e agenda falsa para testes |
| `src/agente_salao/whatsapp` | API oficial da Meta, webhook e canal falso |
| `src/agente_salao/transcricao` | Transcrição de áudios (Google Speech-to-Text) e versão falsa |
| `src/agente_salao/armazenamento` | Firestore e memória |
| `src/agente_salao/espera.py` | Espera, "digitando..." e novas tentativas de envio (Cloud Tasks em `tarefas.py`) |
| `src/agente_salao/lembretes.py` | Rotina de lembretes |
| `src/agente_salao/exclusao.py` | Exclusão de dados por prazo e a pedido |
| `src/agente_salao/atendimento.py` | Comandos do dono e atendimento humano |
| `src/agente_salao/painel` | Painel do dono: entrada, regras e rotas (página em `estatico/painel.html`) |
| `src/agente_salao/avisos.py` | Rotina de avisos: convites (`retoque.py`), parcelas (`pacotes.py`) e resumo de encomendas (`encomendas.py`) |
| `src/agente_salao/simulador.py` | Simulador web com clientes fictícias (`/simulador`) |
| `config/salao.yaml` | Serviços (com descrição e valor), perguntas frequentes e horários do salão |
| `scripts/implantar.sh` | Implantação no Cloud Run |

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
- [Nome da cliente](specs/010-nome-da-cliente/spec.md) — MVP
- [Dúvidas sobre serviços](specs/011-duvidas-sobre-servicos/spec.md) — MVP
- [Conversa humanizada](specs/012-conversa-humanizada/spec.md) — MVP
- [Simulador web](specs/009-simulador-web/spec.md) — apoio ao MVP
- [Fotos e áudios para o dono](specs/013-midia-para-o-dono/spec.md) — Versão completa
- [Exclusão de dados](specs/014-exclusao-de-dados/spec.md) — Versão completa
- [Painel do salão](specs/007-painel-do-salao/spec.md) — Versão completa
- [Lembrete de retoque](specs/015-lembrete-de-retoque/spec.md)
- [Pacotes e parcelas](specs/016-pacotes-e-parcelas/spec.md)
- [Produtos e encomendas](specs/017-produtos-e-encomendas/spec.md)
- [Relatórios](specs/008-relatorios/spec.md) — Futuro

## Automações do Claude Code

Ficam em `.claude/` e valem para quem usa o Claude Code neste repositório.

| Automação | O que faz |
|---|---|
| Hook `proteger_arquivos.py` | Bloqueia edição de `.env` e `credentials*.json`; pede confirmação antes de mexer em `specs/` e na constituição |
| Hook `formatar_python.sh` | Roda `ruff format` e `ruff check --fix` em cada `.py` editado |
| Hook `preparar_sessao.sh` | Instala as dependências nas sessões na nuvem |
| Agente `revisor-spec-privacidade` | Revisa mudanças contra as specs, a constituição e as regras de privacidade |
| Skill `/simular-conversa` | Simula uma conversa com o agente usando adaptadores falsos, sem Meta, Google ou Gemini |
