# Plano técnico: Nome da cliente

## Contexto técnico

- Python 3.12, FastAPI, pacote `agente_salao` em `src/`
- Testes com pytest; lint e formatação com ruff
- Mudança no `Agente` (máquina de estados), no `Repositorio` e em `textos`

## Checagem da constituição

- [x] Nunca marcar mais clientes no mesmo horário do que o serviço permite: a checagem na confirmação não muda
- [x] O Google Calendar é a fonte da verdade da agenda: o nome só vai para o evento criado
- [x] O agente nunca confirma nada que não esteja na agenda: a confirmação continua depois do nome
- [x] Dados de clientes protegidos conforme a LGPD: a resposta com o nome não passa pelo modelo de IA; política de privacidade atualizada

## Modelo de dados

- Firestore, coleção `clientes`, documento = telefone: `{nome, atualizado_em}`
- `Repositorio.obter_nome_cliente(telefone) -> str | None` e `salvar_nome_cliente(telefone, nome)`
- `Conversa`: novo estado `pedindo_nome` e campo `nome_dispensado` (a cliente não informou um nome válido duas vezes; não perguntar de novo nesta conversa)

## Fluxo

1. `processar` busca o nome guardado. O nome do turno passa a ser: guardado > perfil do WhatsApp > "Cliente". O nome guardado também entra na lista de nomes removidos do texto antes da IA
2. Se a conversa está em `pedindo_nome`, a mensagem vai para `_receber_nome` **sem** chamar o interpretador
3. `_pedir_confirmacao` com ação `marcar`, cliente sem nome guardado, fora da procuração do dono e sem `nome_dispensado`: guarda o horário escolhido, muda para `pedindo_nome` e pergunta o nome
4. `_receber_nome`: pedido de pessoa → humano; "não"/"desisto" → reinicia; nome válido → guarda e pede confirmação; inválido → pergunta de novo uma vez, depois segue com o nome do perfil
5. `#marcar` do dono guarda o nome informado se a cliente ainda não tiver um

## Estratégia de testes

Testes de aceitação em `tests/test_nome_cliente.py`, um por critério, com `RepositorioMemoria`, `CalendarioFake` e `InterpretadorRegras`. O teste de privacidade usa o `GeminiInterpretador` com transporte falso e confere que a resposta com o nome não gera chamada ao modelo. Nos testes antigos, a cliente padrão já tem nome guardado (cliente que volta).

## Riscos

- Cliente responder outra coisa na hora do nome (ex.: "pode ser às 15h"): tem número, não é aceito como nome; o agente pergunta de novo e, na segunda, segue sem o nome
- Nome estranho aceito (ex.: "Beleza"): palavras comuns de conversa são recusadas; o dono pode corrigir no evento
