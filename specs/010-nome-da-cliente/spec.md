# Spec: Nome da cliente

- Status: Aprovada pelo Léo em 2026-12-17
- Prioridade: MVP
- Depende de: Agente de conversa
- Constituição: [00-constituicao](../../docs/sdd/00-constituicao.md)

## Objetivo

Garantir que o horário fique na agenda com o nome que a própria cliente informa, e não com o nome do perfil do WhatsApp, que muitas vezes é apelido, emoji ou está vazio. O agente pergunta o nome uma única vez, na primeira marcação, e guarda para as próximas.

## Histórias de usuário

- Como dono do salão, quero ver na agenda o nome de verdade da cliente, mesmo quando ela não está salva nos meus contatos
- Como cliente nova, quero informar meu nome uma vez só, sem precisar repetir nas próximas marcações
- Como cliente que já informou o nome, quero marcar sem nenhuma pergunta a mais

## Critérios de aceitação

- [ ] Dado uma cliente sem nome guardado, quando ela escolhe um horário para marcar, então o agente pergunta o nome antes de pedir a confirmação, e nada é criado na agenda
- [ ] Dado a pergunta do nome, quando a cliente responde com o nome (por exemplo "Ana", "meu nome é Ana Paula" ou "sou a Ana"), então o agente guarda o nome, agradece e pede a confirmação do horário
- [ ] Dado uma cliente que informou o nome e confirmou, quando o evento é criado, então o evento leva o nome informado, não o do perfil do WhatsApp
- [ ] Dado uma cliente com nome guardado, quando ela marca de novo, então o agente não pergunta o nome
- [ ] Dado a pergunta do nome, quando a cliente responde algo que não parece um nome, então o agente pergunta de novo uma vez; se de novo não parecer um nome, segue com o nome do perfil do WhatsApp (ou "Cliente") sem guardar
- [ ] Dado a pergunta do nome, quando a cliente diz que não quer mais ("não", "desisto"), então o agente não marca nada
- [ ] Dado a pergunta do nome, quando a cliente pede para falar com uma pessoa, então a conversa passa para um humano
- [ ] Dado a resposta com o nome, quando o agente a processa, então ela não é enviada ao modelo de IA
- [ ] Dado uma cliente sem nome guardado, quando ela só remarca, cancela ou consulta, então o agente não pergunta o nome
- [ ] Dado o dono marcando por uma cliente com "#marcar <telefone> <nome>: <pedido>", quando a cliente ainda não tem nome guardado, então o nome informado pelo dono é guardado

## Entidades envolvidas

Cliente (nome, telefone), Conversa, Agendamento (ver [domínio](../../docs/sdd/03-dominio.md))

## Regras de negócio aplicáveis

- Telefone e nome do cliente não vão para o modelo de IA
- Confirmação explícita do cliente antes de criar o horário
- Dados de clientes protegidos conforme a LGPD: o nome guardado entra na política de privacidade e na exclusão a pedido

## Fora de escopo deste módulo

- A cliente trocar o nome guardado sozinha pelo WhatsApp (o dono corrige no evento ou pede ao Léo)
- Pedir outros dados (e-mail, aniversário, CPF)
- Perguntar o nome em remarcação, cancelamento ou consulta

## Decisões tomadas no detalhamento

- "Cliente nova" é qualquer telefone sem nome guardado no cadastro de clientes. Quem já marcou antes desta mudança também recebe a pergunta uma vez
- A pergunta vem depois de escolher o horário e antes do "Responda SIM", para não atrasar quem só quer ver horários
- O nome é lido pelo próprio código, sem IA: tira começos como "meu nome é", "me chamo", "sou a", e aceita de 2 a 60 letras, em até 6 palavras, sem números
- Nome escrito todo em minúsculas ou maiúsculas é ajustado ("ana paula" vira "Ana Paula")
- O cadastro de clientes fica no Firestore, um documento por telefone

## Checklist de revisão da spec

- [x] Sem detalhes de implementação (o quê e porquê, não o como)
- [x] Todo requisito é testável
- [x] Nenhum [NEEDS CLARIFICATION] restante
- [x] Aprovada pelo dono do produto
