# Plano técnico: Lembrete de retoque

## Checagem da constituição

- [x] O Google Calendar é a fonte da verdade: atendimentos, faltas e horários futuros são lidos dele
- [x] LGPD: sem autorização registrada não há convite; a política de privacidade muda na mesma entrega
- [x] A IA só classifica: "PARAR" é reconhecido sem ela

## Como funciona

- `retoque.py`: a pergunta depois da primeira marcação, o pedido para parar, a resposta ao convite e o envio
- `avisos.py`: janela de 24 horas e a rotina `/tarefas/avisos`, de hora em hora, das 9h às 18h
- `convites_enviados` (Firestore): um registro por convite, gravado antes do envio para não repetir
- A resposta ao convite vale por 7 dias. O convite não mexe na conversa guardada, para não adiar a exclusão de dados da spec 014
- Um convite sai até 30 dias depois do prazo. Mais tarde que isso, não: ligar o recurso não pode disparar convites antigos
- Falta é o estado `faltou` no próprio evento do Google

## Riscos

- A Meta pode recusar ou limitar mensagens de marketing sem avisar na hora
- 3 falhas seguidas param a rodada; ela recomeça na próxima hora
