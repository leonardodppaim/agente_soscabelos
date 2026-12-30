# Plano técnico: Painel do salão

## Checagem da constituição

- [x] O Google Calendar é a fonte da verdade: o painel lê e grava direto nele; se falhar, mostra erro
- [x] Nunca marcar mais clientes do que o serviço permite: mesma checagem e mesma trava do agente
- [x] LGPD: acesso só do dono, sem guardar códigos em claro; apagar dados segue a spec 014

## Como funciona (`painel/`)

- `acesso.py`: `#painel` cria um código de uso único (10 minutos). Ele vai depois do `#` da URL, para não passar pelos registros do servidor, e só é gasto quando o dono toca em "Entrar", porque o WhatsApp abre links para montar a prévia. A sessão fica em cookie HttpOnly, Secure e SameSite=Strict por 30 dias. O Firestore guarda só o hash
- `servico.py`: regras sem HTTP. As mudanças usam a trava do `Atendente`, para não cruzar com uma resposta em andamento
- `rotas.py`: toda rota exige a sessão e o cabeçalho `X-Painel`; um teste percorre todas elas
- `estatico/painel.html`: página única, sem dependências externas, com CSP por nonce. Textos entram por `textContent`
- O dono pode marcar fora do expediente, mas não acima do limite do serviço
- Aviso à cliente fora das 24 horas usa o modelo `aviso_horario`. Se falhar, o painel diz que ela não foi avisada

## Riscos

- Quem tiver o celular desbloqueado do dono entra no painel. Para isso existe "sair de todos os aparelhos"
- A Meta pode recusar um aviso depois de aceitá-lo; nesse caso, o painel não fica sabendo
