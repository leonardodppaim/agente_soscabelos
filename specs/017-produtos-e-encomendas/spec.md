# Spec: Produtos e encomendas

- Status: Em revisão (aguardando aprovação do Léo)
- Prioridade: Versão completa, etapa 5
- Depende de: Painel do salão, Agente de conversa, Atendimento humano
- Constituição: [00-constituicao](../../docs/sdd/00-constituicao.md)

## Objetivo

A cliente encomenda pelo WhatsApp os produtos que o salão vende, o dono recebe a lista de compras pronta e a cliente é avisada quando o produto chega.

## Histórias de usuário

- Como cliente, quero saber o preço de um produto e encomendar pela conversa
- Como dono do salão, quero uma lista do que comprar, sem anotar em papel
- Como cliente, quero ser avisada quando meu produto chegar

## Critérios de aceitação

### Catálogo

- [ ] Dado o painel, quando o dono cadastra um produto, então informa nome, linha, tamanho, preço e uma descrição curta
- [ ] Dado um produto fora de linha, quando o dono o desativa, então o agente para de oferecer e as encomendas em andamento continuam
- [ ] Dado uma pergunta sobre um produto cadastrado, quando chega, então o agente responde só com o que está no cadastro
- [ ] Dado um produto fora do cadastro, quando a cliente pergunta, então a conversa passa para o dono
- [ ] Dado um pedido de indicação ("qual é bom para o meu cabelo?"), quando chega, então a conversa passa para o dono

### Encomenda

- [ ] Dado um pedido de produto, quando a cliente informa o que quer, então o agente mostra produto, tamanho, quantidade e total e pede o SIM
- [ ] Dado um nome que serve para mais de um produto, quando a cliente pede, então o agente mostra as opções e pede que ela escolha
- [ ] Dado a confirmação, quando ela responde SIM, então a encomenda é registrada com o preço daquele momento e o dono a vê no painel
- [ ] Dado uma encomenda ainda não comprada, quando a cliente cancela, então o agente cancela; se já foi comprada, passa para o dono
- [ ] Dado uma cliente que pergunta da encomenda, quando o agente responde, então informa a situação que está no painel
- [ ] Dado uma cliente atendida no balcão, quando o dono registra a encomenda pelo painel, então ela segue o mesmo caminho

### Compras e entrega

- [ ] Dado encomendas novas, quando o dono abre a lista de compras, então vê as quantidades somadas por produto e pode copiar a lista
- [ ] Dado a lista, quando ele marca como comprada, então novas encomendas entram na lista seguinte
- [ ] Dado um produto que chegou, quando o dono marca, então as clientes que o encomendaram recebem o aviso
- [ ] Dado que chegou menos do que o encomendado, quando o dono informa a quantidade, então são avisadas as primeiras que pediram, e as outras continuam esperando
- [ ] Dado um aviso que falha, quando isso acontece, então o painel mostra quem não foi avisada
- [ ] Dado uma retirada, quando o dono marca como entregue, então pode registrar também o pagamento
- [ ] Dado o fim do dia com encomendas novas, quando chega o horário, então o dono recebe um resumo no WhatsApp

## Entidades envolvidas

Cliente, Produto, Encomenda (ver [domínio](../../docs/sdd/03-dominio.md))

## Regras de negócio aplicáveis

- O agente não promete prazo de chegada nem desconto
- O agente só registra a encomenda depois do SIM
- Uma encomenda em andamento impede a exclusão automática dos dados; encomendas antigas são apagadas com a cliente

## Fora de escopo deste módulo

- Controle de estoque, pagamento pelo WhatsApp, entrega em casa e nota fiscal
- Oferecer produtos sem a cliente pedir

## Decisões tomadas no detalhamento

- O pagamento é combinado na retirada; se o dono quiser sinal, ele fala com a cliente
- O aviso de chegada usa um modelo aprovado na categoria utilidade, porque responde a um pedido da cliente
- O resumo do dia vai às 18h e só quando há encomenda nova

## Checklist de revisão da spec

- [x] Sem detalhes de implementação (o quê e porquê, não o como)
- [x] Todo requisito é testável
- [x] Nenhum [NEEDS CLARIFICATION] restante
- [ ] Aprovada pelo Léo
