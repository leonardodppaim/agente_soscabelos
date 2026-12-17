# Spec: Dúvidas sobre serviços

- Status: Aprovada pelo Léo em 2026-12-17
- Prioridade: MVP
- Depende de: Configuração do salão, Agente de conversa
- Constituição: [00-constituicao](../../docs/sdd/00-constituicao.md)

## Objetivo

Responder pelo WhatsApp as dúvidas mais comuns das clientes (se o salão faz um procedimento, como funciona, quanto tempo leva, quanto custa, formas de pagamento etc.) usando só o que o dono cadastrou, e passar para um humano tudo o que não estiver cadastrado.

## Histórias de usuário

- Como cliente, quero saber se o salão faz um procedimento, como funciona, quanto tempo leva e quanto custa, sem esperar o dono responder
- Como cliente, quero ver a lista de serviços com duração e valor
- Como cliente, quero tirar dúvidas gerais (pagamento, endereço) a qualquer hora
- Como dono do salão, quero que o agente nunca invente preço ou procedimento: o que não estiver cadastrado vem para mim

## Critérios de aceitação

- [ ] Dado um serviço cadastrado, quando a cliente pergunta sobre ele (como funciona, quanto tempo, quanto custa), então o agente responde com a descrição, a duração e o valor cadastrados e pergunta se ela quer marcar
- [ ] Dado um serviço com valor "a partir de", quando o agente informa o valor, então diz "a partir de"
- [ ] Dado um serviço sem valor cadastrado, quando a cliente pergunta, então o agente diz que o valor é sob consulta, sem inventar número
- [ ] Dado a resposta sobre um serviço, quando a cliente depois diz só o dia ("amanhã"), então o agente oferece horários daquele serviço
- [ ] Dado a pergunta "quais serviços vocês fazem?" ou "qual a tabela de preços?", quando o agente responde, então lista todos os serviços com duração e valor
- [ ] Dado uma pergunta frequente cadastrada (ex.: formas de pagamento), quando a cliente pergunta, então o agente responde com o texto cadastrado
- [ ] Dado uma pergunta sobre um procedimento que não está cadastrado, quando o agente responde, então não diz que o salão faz nem que não faz: avisa que vai chamar o responsável e passa a conversa para um humano
- [ ] Dado uma conversa escolhendo horário ou confirmando, quando a cliente faz uma dúvida, então o agente responde e lembra o passo pendente, sem perder as opções
- [ ] Dado qualquer dúvida, quando o agente consulta o modelo de IA, então só o texto da mensagem vai ao modelo, sem nome nem telefone, e a resposta enviada à cliente vem do cadastro, não do modelo

## Entidades envolvidas

Serviço (nome, duração, preço, descrição, observações), Pergunta frequente (tema, resposta), Conversa (ver [domínio](../../docs/sdd/03-dominio.md))

## Regras de negócio aplicáveis

- O agente nunca confirma nada que não esteja cadastrado; na dúvida, passa para um humano
- Telefone e nome do cliente não vão para o modelo de IA
- O modelo de IA só identifica a dúvida; o texto da resposta vem do cadastro do salão

## Fora de escopo deste módulo

- Negociar preço, dar desconto ou orçamento personalizado
- Fotos de trabalhos, catálogo com imagens
- O modelo de IA escrever respostas livres
- Cadastrar dúvidas pelo WhatsApp (o cadastro é no arquivo de configuração do salão)

## Decisões tomadas no detalhamento

- Cada serviço ganha, no arquivo de configuração, os campos opcionais `descricao`, `observacoes` e `preco_a_partir`
- Perguntas frequentes ficam em `perguntas_frequentes` no arquivo de configuração: id, tema (para a IA reconhecer), resposta e palavras-chave (para a reserva por regras)
- Procedimento não cadastrado passa para humano em vez de responder "não fazemos", porque o salão pode fazer algo que só não está cadastrado
- Dúvida dita pelo dono no modo `#marcar` não passa para humano (o dono já é o humano)

## Checklist de revisão da spec

- [x] Sem detalhes de implementação (o quê e porquê, não o como)
- [x] Todo requisito é testável
- [x] Nenhum [NEEDS CLARIFICATION] restante
- [x] Aprovada pelo dono do produto
