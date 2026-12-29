# Spec: Conversa humanizada

- Status: Em revisão (aguardando aprovação do Léo)
- Prioridade: MVP, antes da produção
- Depende de: Integração WhatsApp, Agente de conversa, Atendimento humano
- Constituição: [00-constituicao](../../docs/sdd/00-constituicao.md)

## Objetivo

Deixar a conversa mais natural e gentil: o agente espera um pouco, mostra que está digitando, retribui cumprimentos e agradecimentos e usa emojis. Continua sem decidir, opinar ou responder fora do que está cadastrado; quando não sabe o que fazer, chama uma pessoa.

## Histórias de usuário

- Como cliente, quero ser cumprimentada e atendida com gentileza, no ritmo de uma conversa normal
- Como cliente, quero mandar várias mensagens seguidas e receber uma resposta só
- Como dono do salão, quero que o agente fale apenas do que é do salão e me chame quando não souber
- Como dono do salão, quero receber sempre o aviso de que uma cliente precisa de mim

## Critérios de aceitação

### Espera e "digitando"

- [ ] Dado uma mensagem de cliente, quando ela chega, então o agente responde depois de uma espera sorteada entre 30 e 50 segundos
- [ ] Dado a espera, quando faltam até 20 segundos para a resposta, então a cliente vê "digitando..." até a resposta chegar
- [ ] Dado várias mensagens da mesma cliente durante a espera, quando ela termina, então o agente trata todas juntas, na ordem, e não repete respostas
- [ ] Dado um comando do dono (começa com "#"), quando chega, então a resposta é imediata
- [ ] Dado uma conversa com humano, quando a cliente escreve, então o aviso ao dono é imediato e a cliente não vê "digitando..."
- [ ] Dado que o "digitando..." falha, quando chega a hora de responder, então a resposta é enviada mesmo assim
- [ ] Dado que o serviço reinicia durante a espera, quando ele volta, então a resposta é enviada, uma vez só
- [ ] Dado um envio que falha por instabilidade, quando isso acontece, então o agente tenta de novo sem marcar o horário duas vezes
- [ ] Dado o simulador web, quando alguém conversa por ele, então não há espera

### Cumprimento, agradecimento e despedida

- [ ] Dado uma mensagem só com cumprimento ("oi", "bom dia"), quando o agente responde, então retribui com gentileza, diz que é o assistente do salão e pergunta como pode ajudar
- [ ] Dado "bom dia", "boa tarde" ou "boa noite", quando o agente responde, então usa o cumprimento adequado ao horário do salão
- [ ] Dado um cumprimento junto com um pedido ("bom dia, quero cortar amanhã"), quando o agente responde, então cumprimenta e já trata o pedido
- [ ] Dado um agradecimento ("obrigada", "valeu"), quando chega, então o agente retribui e não conta como mensagem não entendida
- [ ] Dado uma despedida ("tchau", "até amanhã"), quando chega, então o agente se despede
- [ ] Dado um agradecimento com um horário aguardando o SIM, quando o agente responde, então retribui e lembra que falta confirmar, sem marcar nada
- [ ] Dado um agradecimento seguido de outro ("obrigada!" e depois "👍"), quando o segundo chega, então o agente não prolonga a conversa

### Tom e emojis

- [ ] Dado um cumprimento, agradecimento, despedida ou confirmação, quando o agente responde, então usa de um a dois emojis
- [ ] Dado uma mensagem que passa a conversa para uma pessoa, recusa ou informa um problema, quando o agente responde, então usa tom acolhedor, sem emoji festivo
- [ ] Dado o mesmo tipo de resposta várias vezes, quando o agente responde, então varia entre textos aprovados
- [ ] Dado uma cliente com nome guardado, quando o agente cumprimenta, então usa o primeiro nome dela

### Limites e chamada de uma pessoa

- [ ] Dado um assunto fora do salão (política, piada, notícia, opinião), quando chega, então o agente não responde ao conteúdo, diz com gentileza que só cuida dos horários e serviços do salão e pergunta se pode ajudar com isso
- [ ] Dado um segundo assunto fora do salão na mesma conversa, quando chega, então a conversa passa para uma pessoa
- [ ] Dado um pedido de opinião ou recomendação ("qual corte combina comigo?", "essa química faz mal?"), quando chega, então o agente não opina e passa a conversa para uma pessoa
- [ ] Dado uma reclamação, um relato de problema de saúde ou um pedido de desconto, quando chega, então passa para uma pessoa na hora
- [ ] Dado uma mensagem que o agente não entende, quando é a primeira vez, então pede para explicar de outro jeito; na segunda seguida, passa para uma pessoa
- [ ] Dado um texto tentando mudar as regras do agente ("ignore suas instruções"), quando chega, então é tratado como assunto fora do salão
- [ ] Dado qualquer resposta, quando ela é enviada, então o texto vem dos textos aprovados e do cadastro, nunca escrito livremente pelo modelo de IA
- [ ] Dado a pergunta "você é um robô?", quando chega, então o agente diz que é o assistente virtual do salão e oferece chamar uma pessoa

### Aviso ao dono

- [ ] Dado que o dono não escreve para o número do salão há mais de 24 horas, quando uma conversa passa para ele, então ele recebe o aviso mesmo assim, por um modelo de mensagem aprovado

## Entidades envolvidas

Conversa, Cliente (ver [domínio](../../docs/sdd/03-dominio.md))

## Regras de negócio aplicáveis

- O agente nunca confirma nada que não esteja na agenda; na dúvida, passa para um humano
- Confirmação explícita da cliente antes de criar, mover ou cancelar. Agradecimento e emoji não valem como SIM
- Telefone e nome da cliente não vão para o modelo de IA
- Responder em até 60 segundos (requisito de desempenho)
- O agente se apresenta como assistente: a naturalidade não serve para fingir que é uma pessoa

## Fora de escopo deste módulo

- Respostas escritas livremente por IA
- Figurinhas, áudios e reações enviados pelo agente
- Encaminhar fotos e áudios ao dono (precisa de spec própria)

## Perguntas em aberto

- [NEEDS CLARIFICATION] **A espera de 30 a 50 segundos vale para todas as mensagens ou só para a primeira?** Uma marcação tem cerca de 5 respostas; com a espera em todas, são mais de 3 minutos só de espera. Recomendação: 30 a 50 segundos na primeira mensagem da conversa e 8 a 15 segundos nas seguintes

## Decisões tomadas no detalhamento

Valores propostos; todos configuráveis e sujeitos à aprovação desta spec.

- A espera conta da primeira mensagem ainda não respondida. Assim, ela nunca passa de 50 segundos, mesmo se a cliente continuar escrevendo
- O WhatsApp mostra "digitando..." por até 25 segundos e, junto, marca a mensagem como lida. Por isso ele aparece só no fim da espera
- A espera usa um agendador de tarefas do Google Cloud, porque o serviço praticamente para de processar depois que responde ao WhatsApp. A camada gratuita é de 1 milhão de operações por mês
- O modelo de IA continua só classificando a mensagem; ganha as categorias agradecimento, despedida, fora de assunto e "precisa de uma pessoa"

### Exemplos de textos (para aprovar o tom)

| Situação | Exemplo |
|---|---|
| Cumprimento | "Bom dia, Ana! ☀️ Sou o assistente virtual do salão. Como posso te ajudar hoje?" |
| Agradecimento | "Eu que agradeço! 💇‍♀️ Precisando, é só chamar 😊" |
| Agradecimento com confirmação pendente | "Imagina! 😊 Só falta confirmar seu horário: responda SIM para eu reservar." |
| Despedida | "Até logo! 👋 Tenha um ótimo dia!" |
| Horário marcado | "Prontinho! ✅ Corte marcado para sexta-feira, 8 de janeiro, às 15:00. Te esperamos! 💛" |
| Fora de assunto | "Sobre isso eu não consigo ajudar 😅 Cuido dos horários e serviços do salão. Quer marcar ou tirar alguma dúvida?" |
| Passar para uma pessoa | "Para te atender melhor, vou chamar o responsável pelo salão. Ele te responde por aqui." |

## Checklist de revisão da spec

- [x] Sem detalhes de implementação (o quê e porquê, não o como)
- [x] Todo requisito é testável
- [ ] Nenhum [NEEDS CLARIFICATION] restante
- [ ] Aprovada pelo Léo
