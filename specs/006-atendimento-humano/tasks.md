# Tarefas: Atendimento humano

> [P] = pode rodar em paralelo.

## Testes primeiro

- [x] T001 [P] Testes de passagem para humano e silêncio do agente
- [x] T002 [P] Testes dos comandos do dono

## Implementação

- [x] T003 `passar_para_humano` e aviso ao dono
- [x] T004 Roteador de comandos `#assumir`, `#devolver`, `#responder`, `#agenda`, `#ajuda`

## Aviso ao cliente no #marcar (pendente de aprovação da spec)

- [x] T007 Teste de aceitação: falha no aviso ao cliente não perde a confirmação ao dono nem trava a conversa
- [x] T008 Teste de aceitação: aviso ao cliente usa o modelo aprovado
- [x] T009 `Agente._avisar_cliente` com modelo e tratamento de falha
- [x] T010 Configuração `WHATSAPP_MODELO_AVISO` e passo a passo do modelo em `docs/implantacao.md`

## Fechamento

- [ ] T005 Revisar contra a definição de pronto
- [x] T006 Atualizar README

