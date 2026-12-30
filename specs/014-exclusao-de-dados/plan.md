# Plano técnico: Exclusão de dados

## Checagem da constituição

- [x] O Google Calendar é a fonte da verdade: último atendimento e horários futuros vêm dele
- [x] LGPD: cumpre o prazo publicado e o direito de exclusão

## Como funciona (`exclusao.py`)

- `/tarefas/limpeza`, chamada pelo Cloud Scheduler às 3h17, junta a última atividade de cada telefone (cadastro, conversa e agenda) e apaga quem passou de `RETENCAO_DIAS`. Acima de `RETENCAO_MAX_POR_DIA`, para e avisa o dono
- A agenda é lida antes de tudo; se falhar, ninguém é apagado
- O cadastro e a conversa são apagados por último no banco, e depois os eventos perdem nome e telefone. Se parar no meio, o telefone ainda aparece em algum lugar e a próxima execução termina
- `#apagar <telefone>` mostra o nome e pede `#apagar <telefone> SIM`. A confirmação vai no próprio comando, sem estado
- A agenda é consultada até 5 anos para trás

## Riscos

- Os registros técnicos do Google Cloud seguem o prazo próprio do Google (30 dias por padrão)
