# Node-RED R4 — GET controlado na mesa CCS + New API

Novo seletor em mesa de projeto, separado do R2 webhook, com aliases locais de API por projeto e origem exata. Operação New API `ccs.nodered.prepare_get_draft`, mutates=false, apenas sessão isolada; preview vincula projeto/revisão/alias/perfil/digest fonte/digest fluxo. Export exige confirmação e digest exato, devolve JSON importável inativo. Não há armazenamento de credenciais, URL dinâmica fornecida no HTTP, instalação, deploy remoto ou chamadas fora do loopback. R2 e n8n original permanecem disponíveis. Recusa aliases de outros projetos ou origem divergente, alias duplicado, campos chave/URL, alterações de revisão/digest ou registro. Mantém R3 uma única consulta GET via ponte local controlada, recusa Telegram, clima e múltiplos GET.

## Provas

- 22 grupos HTTP Studio + New API reais (inclui duas contraprovas finais e regressão n8n/R2: pacote R2 idêntico ao JSON publicado).
- 10 verificações DOM fixture com JavaScript original da tela e HTTP real, mudança de alias invalida prévia, download igual à saída New API (11 nós). Projetos sintéticos e registro local byte-idênticos.
- Node-RED 5.0.12 real: pacote baixado executado em cópia temporária habilitada, paridade exata com R3 + 22 verificações de runtime, 13 GETs mock 127.0.0.1, sem cookie ou token encaminhado, com redirect negado, timeout e fallback. Sem ERR_HTTP_HEADERS_SENT. Saída SHA256 f8a1205b9460fa2411b774261f87234027761002f7ae61294e1db67e70267db5 (mesmo fluxo R3 por design).
- Sem Chromium visual nesta rodada; não é homologação gráfica, produção, empacotamento Windows ou integração Telegram.

## Configuração de bancada

Definir CCS_NEW_API_SOURCE (server.py pinado da New API), CCS_NEW_API_NODERED_SOURCE (adaptador R2), CCS_NEW_API_NODERED_GET_SOURCE (adaptador R4: https://github.com/douglascorreacavasso/New-API/blob/f31a9cbc1638a4ac98254a7bdbdbd9b624993d93/programa/candidato/ccs_nodered_get_target.py), CCS_NODERED_API_PROFILES_FILE (arquivo local administrativo, sem segredos). Exemplo sintético:

```json
{"version":1,"profiles":[{"alias":"catalogo-sandbox","project_id":"get-r3","source":"https://example.com/api/status"}]}
```

No runtime, configurar CCS_NR_GET_SOURCE exatamente igual à origem e CCS_NR_GET_BASE exclusivamente http://127.0.0.1:PORTA, isolado sem proxy remoto; variáveis de autenticação ingress CCS_NR_HEADER_NAME/VALUE só ficam no ambiente. A aprovação da ponte real é uma etapa futura. A exportação não configura runtime.

```sh
python experimentos/ccs-nodered-r4/test_http.py
npm install --prefix /tmp/ccs-nodered-r4 --ignore-scripts --no-audit --no-fund node-red@5.0.12
export CCS_NODE_RED_MODULE=/tmp/ccs-nodered-r4/node_modules/node-red
node experimentos/ccs-nodered-r4/test_runtime.js . experimentos/ccs-nodered-r4/generated-flow.json
```

Candidato somente, sem alteração Climex/produção/main.
