# Tarefas: Integração WhatsApp

> [P] = pode rodar em paralelo.

## Preparação

- [x] T001 Interface `CanalMensagens` e `CanalFake`

## Testes primeiro

- [x] T002 [P] Testes de assinatura do webhook
- [x] T003 [P] Testes do parser de payload (texto, não texto, status, duplicada)

## Implementação

- [x] T004 Endpoints de verificação e recebimento
- [x] T005 `MetaCloudAPI` para texto e modelo

## Fechamento

- [ ] T006 Teste manual com o número de teste

## Áudio e mídia (2026-12-18)

- [x] T008 Testes: parser com legenda e id da mídia; agente com áudio transcrito, transcrição ruim, falha, áudio não entendido, mídia com e sem legenda
- [x] T009 `baixar_midia` no canal da Meta e no falso
- [x] T010 `Transcritor` (Google Speech-to-Text v2, falso e desligado)
- [x] T011 Agente: transcrever áudio, usar legenda e passar para o dono quando não der
- [x] T012 Implantação (API e papel do Speech-to-Text), política de privacidade e documentação
- [ ] T013 Teste manual com áudio real pelo número de teste
- [x] T007 Atualizar README

