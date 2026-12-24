# Diagnóstico Windows do engine n8n/Docker — candidato adicional R3

Complementa R3 `c23ce1a51b69853a8c5c3bd618d2968f6c72e4bb`; protege a instalação anterior. Não executa Docker/WSL diretamente e não inicia serviço, engine ou container. Sem credenciais, exposição de porta ou alteração do host.

- `windows_engine_diag.session(api=api)` cria servidor New API efêmero e autenticado de loopback, com uma operação read-only `ccs.n8n.diagnose_engine`, input {}. GET capabilities, POST job, GET status do job e fechamento da sessão. Consulta exclusivamente disponibilidade dos dois named pipes fixos mediante WaitNamedPipe (não conecta), estado de três serviços pela SCM QueryServiceStatus (não altera) e presença de processos autorizados via snapshot Win32. Nenhum PID, caminho, linha de comando ou saída bruta retorna. Resultado de pipe disponível NÃO comprova funcionamento do daemon, autorização ou existência do container; serviço parado isolado não comprova causa porque pode ser opcional. Host do transporte CCS literal, contexto Docker padrão não determina a rota.
- `docker_error_class.classify_stderr(stderr,returncode)`: classificador puro de retorno de transporte *já autorizado e read-only* do CCS. Classes fixas: permission_denied, object_missing, named_pipe_missing, daemon_http_5xx, engine_connection_failed, timeout_or_cancelled, daemon_error, unclassified_failure, metadata_returned. Nunca retorna conteúdo bruto, inclusive quando não reconhecido. Não executar inspeções extras automaticamente. Erro genérico não prova container ausente.
- Gate Windows: três testes do adaptador e dois do classificador aprovados em fixtures; entrada HTTP autenticada e escopo fechado. Um diagnóstico real read-only observou os pipes presentes; uma única inspeção CCS instrumentada por status New API obteve classe daemon_error (exit 1), sem confirmar identity/health. Sem repetição ou start. Relatórios de host ficam privados. Não afirmar n8n operacional ou Telegram pronto.

```
cd programa/candidato
python -B -m unittest -v test_windows_engine_diag test_docker_error_class
```

Próximo gate: se o painel Docker indicar falha, investigar mensagem específica e preservar mounts/volumes; não resetar/reinstalar. Revalidar status com autorização ao restabelecer engine. Não promover esta branch.
