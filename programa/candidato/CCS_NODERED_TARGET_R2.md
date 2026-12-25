# Node-RED R2 — integração CCS + New API

Candidato, não instalação. R1 CLI preservado. Nova área independente na mesa de projeto ("Exportação multidestinos · Node-RED"). Escolhe Node-RED, valida subset, confirma a revisão e baixa somente JSON importável desativado. Não altera conectores n8n, Climex, credenciais, serviços ou arquivos de projeto. O Studio utiliza motor nativo CCS e operação real New API `ccs.nodered.prepare_draft` de escopo único, mutates=false. Operação vinculada a ID, revisão, digest da compilação, digest do fluxo e destino; não aceita chave/URL, nem fluxo do cliente HTTP. O adaptador e o conversor são pinados. Node-RED aceita somente webhook/respostas terminais; Telegram, clima, GET externo e estados são recusados. Nenhuma instalação ou deploy. Credenciais futuras por variáveis CCS_NR_HEADER_NAME e CCS_NR_HEADER_VALUE no runtime, sem valor no JSON.

New API candidato: https://github.com/douglascorreacavasso/New-API/blob/c995a4d5bda15fbb1e85c6da4262e9978c9dcb4d/programa/candidato/ccs_nodered_target.py .

## Provas

- HTTP Studio + LocalServer New API real: 10 verificações aprovadas, incluindo autorização, revisão, destino, chave extra, ação GET incompatível, confirmação e digest. Projeto sintético byte a byte intacto.
- JavaScript da interface em DOM fixture conectado ao HTTP real: 10 checks reportados; 3 chamadas, download idêntico ao resultado New API, 8 nós.
- Node-RED v5.0.12 real: 9 verificações no exato arquivo baixado pelo DOM fixture. Desativado 404; cópia temporária habilitada 5 respostas 200 e 3 recusas 401 em 127.0.0.1. Nada remoto.
- Chromium real tentado, **bloqueado**, /usr/bin/chromium sem binário /usr/lib/chromium/chromium; teste browser incluído mas não aprovado. Sem captura visual nem homologação GUI/Windows. Empacotamento executável ainda pendente.

### Reproduzir

A partir da raiz do checkout CCS, configurar CCS_NEW_API_SOURCE com o server.py pinado New API (R2 anterior), CCS_NEW_API_NODERED_SOURCE com programa/candidato/ccs_nodered_target.py (commit acima), Node disponível; executar:
```sh
python experimentos/ccs-nodered-r2/test_r2_http.py
# instalar runtime oficial em bancada descartável; sem dependência global
npm install --prefix /tmp/ccs-node-red-lab --ignore-scripts --no-audit --no-fund node-red@5.0.12
export CCS_NODE_RED_MODULE=/tmp/ccs-node-red-lab/node_modules/node-red
node experimentos/ccs-nodered-r2/test_r2_runtime.js experimentos/ccs-nodered-r2/generated-flow.json disabled
node experimentos/ccs-nodered-r2/test_r2_runtime.js experimentos/ccs-nodered-r2/generated-flow.json enabled
```
`CCS_REAL_BROWSER=1` ativa teste adicional do Chromium quando disponível. Nenhuma promoção para main.
