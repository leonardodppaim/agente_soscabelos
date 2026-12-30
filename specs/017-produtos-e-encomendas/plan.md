# Plano técnico: Produtos e encomendas

## Checagem da constituição

- [x] A IA só classifica e aponta produtos do catálogo; preço, total e situação vêm do cadastro
- [x] Nada é registrado sem o SIM da cliente
- [x] LGPD: a IA recebe só o catálogo, sem nome nem telefone; a política de privacidade muda na mesma entrega

## Como funciona

- `encomendas.py`: conversa (explicar, escolher, confirmar, consultar, cancelar) e resumo das 18h
- `painel/produtos.py`: catálogo, lista de compras, chegada por ordem de pedido e entrega
- `encomendas` (Firestore): nova → comprada → chegou → entregue, ou cancelada. Guarda o preço da hora do pedido
- O id da encomenda vem do id da mensagem: refazer uma tentativa interrompida não duplica
- "Já comprei" muda só os itens que o dono viu na lista
- Se o preço mudar entre a pergunta e o SIM, o agente pergunta de novo com o preço novo
- Mais de 20 unidades vai para o dono

## Riscos

- Sem o Gemini, a reserva por palavras pode sugerir um produto parecido. O nome completo aparece antes do SIM
- Chegada parcial que não completa o próximo pedido não fica guardada: o painel pede para somar na próxima
