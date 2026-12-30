# Plano técnico: Pacotes, sessões e parcelas

## Checagem da constituição

- [x] O agente nunca confirma pagamento: quem fala de pagamento vai para o dono
- [x] LGPD: valores e situação das parcelas não vão para a IA; a política de privacidade muda na mesma entrega
- [x] O Google Calendar segue como fonte dos horários; a venda guarda só o id do evento descontado

## Como funciona

- `pacotes.py`: consulta pela cliente, reconhecimento de comprovante e lembrete de parcela (na rotina `/tarefas/avisos`)
- `painel/vendas.py`: cadastro, venda, sessões e parcelas
- `vendas` (Firestore): cada venda guarda uma cópia do pacote; mudar o preço não muda vendas antigas
- As somas são comparadas em centavos
- Foto ou documento sem pedido claro, de quem tem parcela em aberto, é tratado como comprovante
- O lembrete é gravado antes do envio, para não repetir

## Riscos

- A Meta pode mudar a categoria do modelo `lembrete_parcela`, se achar que é cobrança ou propaganda
- Só dá para apagar uma venda sem sessão usada nem parcela paga; para as outras, o dono desfaz antes o desconto ou o pagamento
