# Domínio e dados — Agente de Agendamento do Salão

## Domínio e dados

### Entidades principais

- Cliente (nome, telefone)
- Profissional (nome, agenda do Google, serviços que faz, horários de trabalho)
- Serviço (nome, duração, preço, "a partir de", descrição, observações, máximo de atendimentos simultâneos)
- Pergunta frequente (tema, resposta, palavras-chave)
- Agendamento (cliente, profissional, serviço, início, fim, status, id do evento no Google)
- Conversa (telefone, mensagens, estado, atendida por humano?)
- Configuração do salão (horário de funcionamento, regras de antecedência)

### Relacionamentos

- Cliente 1—N Agendamento
- Profissional 1—N Agendamento
- Serviço 1—N Agendamento
- Profissional N—N Serviço
- Cliente 1—N Conversa

### Ciclos de vida

- Agendamento: pendente → confirmado → concluído | cancelado | falta
- Conversa: com o agente → com humano → encerrada
- Conversa com o agente, ao marcar: livre → escolhendo horário → pedindo nome (só cliente sem nome guardado) → confirmando

### Glossário

- Encaixe: horário marcado fora da grade normal
- Falta (no-show): cliente não compareceu
- Atendimento simultâneo: atender mais de um cliente ao mesmo tempo em serviços com tempo de espera (ex.: enquanto o produto age)

### Dados existentes e migração

Importar agenda atual do salão (Google Calendar ou papel?) e lista de clientes, se houver

## Onde cada entidade fica guardada

| Entidade | Onde fica | Observação |
|---|---|---|
| Agendamento | Google Calendar (evento) | Campos extras (cliente, serviço, status) nas propriedades privadas do evento |
| Profissional | Configuração do salão | Um único profissional (o dono) no MVP |
| Serviço | Firestore | |
| Configuração do salão | Firestore | Inclui as perguntas frequentes (spec 011) |
| Cliente | Firestore (`clientes`, um documento por telefone) | Nome informado pela própria cliente na primeira marcação (spec 010); exclusão a pedido do titular |
| Acesso ao painel | Firestore (`acessos`) | Só o resumo (hash) do link e da sessão, com validade (spec 007) |
| Convite | Firestore (`convites_enviados`) | Serviços, atendimentos, data e se ela marcou depois (spec 015) |
| Pacote | Configuração do salão | Nome, serviço, sessões e preço (spec 016) |
| Venda de pacote | Firestore (`vendas`) | Cópia do pacote na venda, sessões usadas e parcelas |
| Produto | Configuração do salão | Nome, linha, tamanho, preço, descrição e se está à venda (spec 017) |
| Encomenda | Firestore (`encomendas`) | Preço da hora do pedido e situação: nova, comprada, chegou, entregue ou cancelada |
| Conversa | Firestore | Estado da conversa, "atendida por humano", últimas mensagens |
| Mensagens em espera | Firestore (`lotes`) | Apagadas assim que a resposta é enviada (spec 012) |
| Mensagens recebidas | Firestore (`mensagens_processadas`) | Só o resumo (hash) do id e o lote em que entrou, por 30 dias: é o que descarta ou completa um reenvio da Meta |
| Arquivos pendentes | Firestore (`midias_pendentes`) | Só a referência na Meta, até o dono escrever ou por 7 dias (spec 013) |
| Log de auditoria | Firestore | Quem criou, mudou ou cancelou cada agendamento. Perde o telefone quando os dados da cliente são apagados (spec 014) |
