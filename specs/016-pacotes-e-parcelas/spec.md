# Spec: Pacotes, sessões e parcelas

- Status: Aprovada pelo Léo em 2026-12-30 ("Apagar venda" incluído com aprovação no mesmo dia)
- Prioridade: Versão completa, etapa 4
- Depende de: Painel do salão, Atendimento humano, Exclusão de dados
- Constituição: [00-constituicao](../../docs/sdd/00-constituicao.md)

## Objetivo

O dono controla os pacotes vendidos, as sessões usadas e as parcelas no Pix, e a cliente recebe um lembrete carinhoso perto do vencimento.

## Histórias de usuário

- Como dono do salão, quero saber quantas sessões cada cliente ainda tem e quem falta pagar
- Como dono do salão, quero que a cliente seja lembrada da parcela sem eu precisar cobrar
- Como cliente, quero saber quantas sessões me restam e quando vence a próxima parcela

## Critérios de aceitação

### Pacotes

- [ ] Dado o painel, quando o dono cadastra um pacote, então informa nome, serviço, número de sessões e preço
- [ ] Dado uma venda, quando o dono a registra para uma cliente, então define o número de parcelas, os valores e os vencimentos, com uma sugestão mensal pronta
- [ ] Dado uma venda, quando a soma das parcelas é diferente do total, então o painel avisa e não salva
- [ ] Dado uma venda registrada por engano, sem sessão usada nem parcela paga, quando o dono toca em "Apagar venda" e confirma, então ela sai do painel e nenhum lembrete é enviado
- [ ] Dado uma venda com sessão usada ou parcela paga, quando o dono abre a venda, então não pode apagá-la
- [ ] Dado um pacote que muda de preço, quando há vendas antigas, então elas não mudam

### Sessões

- [ ] Dado um horário da cliente que já passou, no serviço do pacote, quando o dono abre o painel, então pode descontar a sessão com um toque
- [ ] Dado uma sessão descontada por engano, quando o dono desfaz, então ela volta
- [ ] Dado um pacote sem sessões restantes, quando o dono tenta descontar, então o painel avisa
- [ ] Dado uma cliente que pergunta das sessões ou da próxima parcela, quando o agente responde, então informa só os dados dela, como estão no painel

### Parcelas

- [ ] Dado uma parcela em aberto, quando faltam 3 dias para o vencimento, então a cliente recebe um lembrete gentil com o valor, a data e a chave Pix do salão
- [ ] Dado uma parcela paga, quando chegaria a hora do lembrete, então nada é enviado
- [ ] Dado um lembrete enviado, quando o tempo passa, então não é repetido para a mesma parcela
- [ ] Dado uma parcela vencida, quando não está paga, então a cliente não recebe cobrança automática; o dono vê a lista no painel e decide
- [ ] Dado uma cliente que diz que pagou, manda comprovante, pede prazo ou questiona o valor, quando chega, então a conversa passa para o dono
- [ ] Dado o dono que confere o Pix, quando marca a parcela como paga, então ficam guardadas a data e a forma, e ele pode desfazer
- [ ] Dado uma chave Pix não cadastrada, quando o dono ativa os lembretes, então o painel pede a chave antes

## Entidades envolvidas

Cliente, Agendamento, Pacote, Venda de pacote, Parcela (ver [domínio](../../docs/sdd/03-dominio.md))

## Regras de negócio aplicáveis

- O agente nunca confirma um pagamento, dá desconto ou muda prazo: isso é do dono
- Valores e situação de pagamento não vão para o modelo de IA
- Uma venda com parcela em aberto ou sessão restante impede a exclusão automática. No pedido da cliente, o painel avisa o dono antes

## Fora de escopo deste módulo

- Cobrar, gerar Pix automático ou confirmar pagamento pelo banco
- Juros, multa, nota fiscal e controle de caixa
- Parcelas de serviços avulsos, fora de pacote

## Decisões tomadas no detalhamento

- 3 dias de antecedência, configurável no painel
- O lembrete não tem promoção nem outro assunto, para a Meta aceitá-lo como utilidade, a categoria mais barata
- Sem cobrança automática de atraso: evita constranger a cliente
- Sessão é descontada pelo dono, não sozinha, porque a cliente pode ter faltado ou feito outro serviço

## Checklist de revisão da spec

- [x] Sem detalhes de implementação (o quê e porquê, não o como)
- [x] Todo requisito é testável
- [x] Nenhum [NEEDS CLARIFICATION] restante
- [x] Aprovada pelo Léo
