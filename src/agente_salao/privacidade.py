"""Página pública de política de privacidade (exigida pela Meta para publicar o app)."""

from __future__ import annotations

from html import escape

from .dominio import ConfiguracaoSalao

ATUALIZADA_EM = "30 de dezembro de 2026"


def pagina_privacidade(config: ConfiguracaoSalao) -> str:
    salao = escape(config.nome)
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Política de privacidade — {salao}</title>
<style>
body{{margin:0;font:17px/1.6 system-ui,sans-serif;color:#1d1d1f;background:#fff}}
main{{max-width:720px;margin:0 auto;padding:32px 20px 64px}}
h1{{font-size:30px;line-height:1.2}} h2{{font-size:20px;margin-top:32px}}
small{{color:#555}}
</style>
</head>
<body>
<main>
<h1>Política de privacidade — {salao}</h1>
<small>Atualizada em {ATUALIZADA_EM}</small>

<p>Esta política explica como o {salao} trata os dados pessoais de quem conversa com o
assistente de agendamento pelo WhatsApp, conforme a Lei Geral de Proteção de Dados
(Lei nº 13.709/2018, LGPD).</p>

<h2>Quem é o responsável</h2>
<p>O controlador dos dados é o {salao}. Para falar sobre seus dados, mande uma mensagem
para o WhatsApp do salão.</p>

<h2>Quais dados usamos</h2>
<ul>
<li>Número de telefone e nome do seu perfil no WhatsApp;</li>
<li>O nome que você informar ao assistente na primeira marcação, guardado para as próximas;</li>
<li>As mensagens que você envia ao assistente, incluindo áudios, fotos e outros arquivos;</li>
<li>Sua resposta, quando o salão perguntar se você aceita receber convites,
e os convites enviados;</li>
<li>Seus agendamentos: serviço, data, horário e situação (marcado, remarcado, cancelado);</li>
<li>Os pacotes que você comprar no salão: sessões usadas, parcelas, vencimentos e pagamentos;</li>
<li>Os produtos que você encomendar: quantidade, preço, situação e pagamento.</li>
</ul>

<h2>Para que usamos</h2>
<p>Somente para marcar, remarcar, cancelar e consultar seus horários, enviar a confirmação
e o lembrete do atendimento, controlar seus pacotes, lembrar do vencimento das parcelas,
cuidar das suas encomendas e permitir que o responsável pelo salão atenda você quando for
preciso. Não vendemos seus dados.</p>
<p><strong>Convites de retoque:</strong> se você autorizar, o salão também avisa quando estiver
perto da hora de voltar. Sem a sua autorização, nenhum convite é enviado. Para parar de receber,
responda <strong>PARAR</strong> a qualquer momento. Não enviamos outras propagandas.</p>

<h2>Base legal</h2>
<p>Execução de contrato e de procedimentos preliminares a pedido do titular (art. 7º, V, da
LGPD): os dados são necessários para prestar o serviço que você agenda. Os convites de
retoque dependem do seu consentimento (art. 7º, I).</p>

<h2>Com quem os dados são compartilhados</h2>
<ul>
<li><strong>Responsável pelo salão:</strong> recebe no WhatsApp dele as fotos, os vídeos e os
documentos que você envia e, quando a conversa passa para ele, também as mensagens e os
áudios. O sistema não guarda esses arquivos.</li>
<li><strong>Meta (WhatsApp):</strong> transmite as mensagens entre você e o salão.</li>
<li><strong>Google (Google Calendar e Google Cloud):</strong> guarda a agenda do salão e o
histórico das conversas, em servidores que podem ficar fora do Brasil.</li>
<li><strong>Google (Cloud Speech-to-Text):</strong> transforma seus áudios em texto. O áudio
não é guardado pelo salão: é transcrito e descartado. Ele não é enviado ao Gemini.</li>
<li><strong>Google (Gemini):</strong> ajuda o assistente a entender o texto das mensagens.
Antes de enviar, o assistente retira seu nome e seu telefone, e a mensagem em que você
informa seu nome não é enviada. Fotos e vídeos não são enviados. O Google pode usar esse texto
para melhorar os próprios produtos.</li>
</ul>

<h2>Por quanto tempo guardamos</h2>
<p>Enquanto você tiver horários marcados, sessões a usar, parcelas em aberto ou
encomendas em andamento, e por até 12 meses depois do último atendimento, compra ou contato.
Depois disso, os dados são apagados automaticamente, e os horários antigos ficam na agenda sem
seu nome e telefone, salvo quando a lei exigir guardar por mais tempo.</p>

<h2 id="exclusao">Seus direitos e como pedir a exclusão</h2>
<p>Você pode pedir a qualquer momento: confirmação de que tratamos seus dados, acesso,
correção, exclusão, informação sobre compartilhamento e revogação do consentimento, quando
for o caso. Para pedir, mande pelo WhatsApp do salão a mensagem
<strong>"quero apagar meus dados"</strong> ou, para os outros pedidos,
<strong>"quero falar com uma pessoa"</strong>. O pedido de exclusão é
atendido em até 15 dias. Você também pode reclamar à Autoridade Nacional de Proteção de
Dados (ANPD).</p>

<h2>Segurança</h2>
<p>O acesso aos dados é restrito ao responsável pelo salão e ao sistema de agendamento. As
chaves de acesso ficam em cofre protegido e as comunicações com o WhatsApp são verificadas
por assinatura digital.</p>

<h2>Mudanças nesta política</h2>
<p>Quando esta política mudar, a data no topo da página será atualizada.</p>
</main>
</body>
</html>"""
