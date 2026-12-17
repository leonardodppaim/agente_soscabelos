# Plano técnico: Dúvidas sobre serviços

## Contexto técnico

- Python 3.12, FastAPI, pacote `agente_salao` em `src/`
- Testes com pytest; lint e formatação com ruff
- Mudanças em `dominio`, `interpretador` (Gemini e regras) e `Agente`

## Checagem da constituição

- [x] Nunca marcar mais clientes no mesmo horário do que o serviço permite: não mexe na marcação
- [x] O Google Calendar é a fonte da verdade da agenda: não mexe na agenda
- [x] O agente nunca confirma nada que não esteja na agenda: as respostas vêm só do cadastro; o que não está cadastrado vai para humano
- [x] Dados de clientes protegidos conforme a LGPD: o modelo continua recebendo só o texto limpo

## Modelo de dados

- `Servico`: `descricao: str = ""`, `observacoes: str = ""`, `preco_a_partir: bool = False`
- `PerguntaFrequente`: `id`, `tema`, `resposta`, `palavras: list[str]`
- `ConfiguracaoSalao.perguntas_frequentes: list[PerguntaFrequente] = []`
- `Interpretacao`: `pergunta: str | None` (id da pergunta frequente ou `lista_servicos`) e `fora_da_lista: bool`

## Interpretação

- Nova intenção `duvida`
- Gemini: o esquema passa a ser montado por configuração, com `pergunta` limitada aos ids cadastrados mais `lista_servicos`, e `fora_da_lista` para procedimento não cadastrado. As instruções listam serviços e temas das perguntas frequentes
- Regras (reserva): palavra-chave de pergunta frequente → essa pergunta; frase de pergunta ("quanto custa", "como funciona", "vocês fazem"...) sem data nem hora → `duvida`; "vocês fazem X" sem serviço reconhecido → `fora_da_lista`; "quais serviços", "tabela", "preços" → `lista_servicos`

## Resposta (código, não IA)

1. Pergunta frequente reconhecida → resposta cadastrada
2. Serviço reconhecido (ou o serviço da conversa, se a pergunta não diz qual) → ficha: nome, descrição, duração, valor, observações, "Quer marcar? É só me dizer o dia."; com a conversa livre, o serviço fica guardado
3. `fora_da_lista` → "vou chamar o responsável" e passa para humano
4. Resto → lista de serviços
5. Se a conversa estava escolhendo horário ou confirmando, acrescenta o lembrete do passo pendente

## Estratégia de testes

Testes de aceitação em `tests/test_duvidas.py`, um por critério, com `InterpretadorRegras`; mais um teste do `GeminiInterpretador` com transporte falso para o esquema e a conversão de `duvida`.

## Riscos

- Regras confundirem pergunta com pedido de marcação: a frase de pergunta só vira dúvida sem data e sem hora
- Cadastro incompleto: sem descrição, a ficha mostra só duração e valor; sem valor, "sob consulta"
