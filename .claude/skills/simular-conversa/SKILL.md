---
name: simular-conversa
description: Simula uma conversa de WhatsApp com o agente do salão usando agenda, canal e armazenamento falsos, sem Meta, Google ou Gemini.
disable-model-invocation: true
argument-hint: "[mensagens separadas por | ou caminho de um roteiro]"
---

Simule a conversa pedida rodando, na raiz do repositório:

```bash
python .claude/skills/simular-conversa/simular.py "<mensagem 1>" "<mensagem 2>" ...
```

- Cada argumento é uma mensagem do cliente. Prefixe com `dono:` para mensagens do dono
  (por exemplo `"dono:#agenda"`).
- `--agora 2027-01-12T10:00` fixa a data e hora (padrão: agora). `--roteiro arquivo.txt` lê uma
  mensagem por linha.
- Usa só o interpretador por regras: nenhum texto sai da máquina.

Argumentos do usuário: $ARGUMENTS

Se vierem separados por `|`, passe cada parte como uma mensagem. Sem argumentos, rode um roteiro
de exemplo: `"oi" "quero um corte amanhã à tarde" "1" "sim" "meus horários"`.

Depois mostre a conversa e aponte respostas estranhas, confusas ou que contrariem as specs em
`specs/004-agente-de-conversa/spec.md` e `specs/006-atendimento-humano/spec.md`.
