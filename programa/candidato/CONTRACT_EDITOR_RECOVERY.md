# New API — contracts-editor-recovery-candidate
**Candidata nova**, não recuperação da V0.2 histórica. A fonte V0.2 não foi localizada (ramo remoto v02 inexistente; operacional V0.1 pinado 37da9d3a19ddb030a1fd24359d58b3ae32eb786c). Não integra nem modifica R3 c23ce1a5, Docker, n8n ou CCS. Sem publicação, instalação ou versão estável alterada.

## O incremento
Flag opcional --contracts-editor cria bancada no mesmo servidor real V0.1. Sem flag, rota/contratos/catálogo antigos mantidos e editor retorna 404; escopo restrito nunca autoriza editor. Link inserido apenas no portal habilitado, 17 mesas e protótipos permanecem intactos.
- Subconjunto OpenAPI 3.1 fechado: somente serviços /fixture/..., operationId fixture.editor.*, servidores relativos "/", até 8 ops, schemas tipados e sem $ref, regex arbitrário, URLs externos, segredos ou execução.
- Versões imutáveis em memória por sessão, SHA canônico, CAS, no-op não cria revisão, versão semântica distinta. Diff por operação adicionada/removida/alterada. Limites 8 contratos e 16 versões.
- Geração Python real de cliente da revisão selecionada, usa o validador nativo V0.1 e JSON canônico; prepare/accept/invoke com transporte fornecido explicitamente por consumidor. Não abre rede nem chama serviço por conta própria. Cliente realmente importado e validado em teste in-process.
- UI valida arbitrários exemplos de entrada/saída selecionados na revisão, incluindo tipos estritos. JSON bruto enviado ao decoder nativo para proteger contra chaves duplicadas. Experiência sanitizada (IDs/hashes/versões/booleanos) em memória, exportável JSON. Não há persistência de banco, captura de tráfego, leitura de arquivos do usuário ou credencial salva.
- O editor é local e sintético, não executor OpenAPI genérico, não SDK de rede e não geração multiplataforma.

## Evidência
28/28 HTTP real (contrato→v1→v2→diff→cliente importado→validação, negativos de escopo/host/origin/token/CAS/chaves duplicadas/ref/servidor remoto, operação externa recusada). 13/14 UI Edge headless real (17 nav, editor, duas versões, download Python SHA exato, positivos/negativos, download experiência, zero JS errors); gate strict zero-egresso falhou por 8 requests de host de proteção Kaspersky, não desativado nem contornado. Nenhuma API externa chamada pela aplicação. Regressões base 10/10. 35 arquivos de protótipo (17 HTML e demais assets conforme recibo) idênticos; apenas server.py modificado e quatro arquivos adicionados ao código base, fora provas.

## Reproduzir/merge futuro
1. Obter clone descartável da branch operacional pinada e verificar SHA original server.py no recibo; aplicar server-opt-in.patch e adicionar contract_editor_recovery.py/web/contracts-editor.*. Executar python -B server.py --contracts-editor de programa/candidato; abrir somente loopback anunciado e usar token temporário da sessão local; jamais publicar/tunelar porta, não gravar token.
2. Testes prove_http.py e prove_ui.py em diretório de QA com baseline e contracts-editor-recovery-candidate como neste checkpoint. python -B -m unittest test_server test_learning.
3. R3 c23ce1a5 é integração pendente: verificar primeiro o pin de server.py/guardas do R3, reaplicar as âncoras opt-in semanticamente (após autenticação/escopo e antes de rotas existentes), não substituir R3 inteiro por esta cópia V0.1, preservar os bloqueios de diagnóstico e novos contratos. Testar regressões próprias R3 em cópia descartável separada antes de qualquer merge. Não há alegação de R3 homologado.
4. Persistência de contratos, versões mais amplas e clientes de SDK/linguagens adicionais exigem fase posterior. Não promover até revisão técnica/visual e autorização.

Teste portavel adicional: python -B -m unittest test_contract_editor_recovery (5/5). A entrada original permanece sem flag.
