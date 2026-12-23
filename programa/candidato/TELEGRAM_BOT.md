# New API — Conector Telegram Bot oficial (candidato)

Base: servidor operacional de Forja Digital nesta branch, com /api/capabilities, /openapi.json e /api/jobs, Bearer temporário, DTOs fechados e execução em 127.0.0.1. O módulo telegram_connector.py não altera a instalação, o n8n, o cadastro de contas ou a configuração do bot. Não faz scraping da sessão de usuário, não opera navegador e não muda webhook. 

**Fontes oficiais:** https://core.telegram.org/bots/api e https://core.telegram.org/bots/webhooks. getUpdates e webhook são alternativas mutuamente exclusivas. O conector consulta getWebhookInfo antes de polling; não desativa webhook. A confirmação do offset implica que atualizações anteriores serão reconhecidas. Use um único cliente de polling autorizado, não junto de Telegram Trigger ativo. Não exponha a aplicação à internet.

## Teste controlado
Na pasta programa/candidato, com Python 3.11+:
```
python -B -m unittest -v test_telegram_connector
```
O teste inicia a API New API real no loopback e envia jobs reais via HTTP; a interface Telegram é um mock estritamente local. A sequência imita um consumidor de workflow (entrada de cidade e saída simulada), não é execução do n8n nem Telegram real. Os testes exercitam contrato, Bearer, webhook ativo, permissão e chat explícito, deduplicação (inclusive instância renovada), 401/403/429, transporte incerto, retentativa limitada e filtro de chats. Não há token real no repositório.

## Operação futura, somente pelo dono e com autorização
1. Configure TELEGRAM_BOT_TOKEN e TELEGRAM_ALLOWED_CHAT_ID localmente, usando segredo protegido e sem eco no terminal. Não adicione esses dados a GitHub, logs, workflow exportado ou documentação. Use diretório privado ACL somente do dono para ledger.sqlite. Sem token ou chat explícitos o processo recusa iniciar.
2. Execute localmente `python -B telegram_connector.py --ledger CAMINHO_PRIVADO/ledger.sqlite`. Inicialmente somente getMe/getWebhookInfo estão habilitados. Não há envio de mensagem por padrão.
3. Use a URL e Bearer local no consumidor autorizado. POST /api/jobs com {"operation":"telegram.bot.getme","input":{}}; consulta GET /api/jobs/{id}. O catálogo /api/capabilities lista operações autorizadas; /openapi.json especifica DTOs.
4. Somente se o dono autorizar polling e o bot estiver sem webhook, reinicie **apenas este conector** com --allow-poll. Envie telegram.bot.getupdates com offset=0, timeout=10, confirm_polling=true, confirm_ack=false. Após processar o resultado, avance next_offset, confirm_ack=true. Não use offset sem confirmar consumo; não rode outro consumidor do mesmo bot. O resultado contém somente mensagens privadas de texto do chat autorizado; os demais updates são ignorados.
5. Somente se o dono autorizar o destinatário e o texto, habilite --allow-send e submeta telegram.bot.sendmessage com chat_id numérico permitido, text, confirm_send=true, idempotency_key estável (por exemplo update:123). A repetição de chave e mesmo conteúdo retorna o ID anterior. Em falha de transporte o resultado é incerto: não reenvie automaticamente, faça revisão manual. Uma chave conflitante é recusada. 401/403 não recebem retentativa; 429 só é repetido uma vez, se retry_after <=5s, senão devolve o prazo. O ledger contém hash do payload, não texto/token.

## n8n
O futuro conector entrega DTOs à automação de clima e aceita a mensagem resultante. A integração real do Docker com o conector loopback requer configuração local explicitamente autorizada; não foi executada nem se propõe abrir portas externas. O fluxo de faculdade previamente instalado continua intacto. Não há credencial real nem validação Telegram end-to-end nesta rodada.
