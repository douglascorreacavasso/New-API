# New API — R3 CCS/n8n, readback e aprendizado
 
Candidato, sem promoção, instalação, start ou ativação. Preserva todos os blobs R2 L4-28 (`dff9276a175accf459c1360ace9a1703ad6d20f7`) e incorpora 24 blobs exatos de `programa/candidato/` da linha operacional `37da9d3a19ddb030a1fd24359d58b3ae32eb786c`, incluindo servidor pin 4177b2dec6f8b81cebee858126e3810c359b3be5 e motor learning.py original.

## Contrato CCS
`ccs_n8n.status_session(preflight,api=api)` permite descoberta autenticada sem workflow/chave. `ccs_n8n.session(preflight,key,workflow_id,graph_sha256,credential_ids,api=api)` retorna servidor loopback efêmero New API. As expectativas são fixadas pelo chamador CCS confiável e chave efêmera capturada apenas na closure. GET /api/capabilities; POST /api/jobs com operação `ccs.n8n.status` e input {} ou `ccs.n8n.verify_workflow` e input {workflow_id,expected_graph_sha256}; GET /api/jobs/{id}. Bearer da sessão obrigatório. Encerrar servidor ao terminar. Preflight CCS pinado deve confirmar identidade do container, address 127.0.0.1, port 5679, state running, health True, container_id/digest 64hex. Falha fechada antes de qualquer GET quando indisponível, e rechecagem após readback.

Grafo SHA256 canonical JSON de {nodes,connections} do grafo bound; mapa de IDs de credencial por tipo fixado pelo CCS (sem valor). GET de workflow específico e metadados de credencial, somente 127.0.0.1:5679; sem redirecionamento, proxy, POST ou comandos Docker. Recibo com ID, digest, estado, contagens, tipo+ID de refs, sem segredos, graph/raw response ou chave. CCS compara nome/settings independentemente. Repetir é leitura idempotente. `ready_for_telegram` permanece false, pois nem grafo ativo prova webhook, validade de segredo ou execução real. Sem chamada Telegram/OpenWeather e sem ativação. A operação real de criação continua pelo CCS, não neste módulo.

## Aprendizado
Linha operacional contém EvidenceGraph estatístico shadow-only sobre fixture sintética em memória, sem acervo real persistido nesta fonte. Backup exclusivo O_EXCL, snapshot com tombstones anti-replay, SHA256, restauração em grafo NOVO mediante digest previamente confiado e verificador original; roundtrip exato, sem regravação de origem e sem promoção de aprendizado. Nenhuma experiência real foi migrada. Procedimento futuro autorizado: inventariar apenas caminhos/versões/contagens/hash pertinentes, criar cópia privada nova, registrar digest, verificar origem intacta, restaurar no candidato somente, comparar contagem, rankings, replay e abstenção; formato desconhecido e recibo sem verificador são recusados. Nunca publicar histórico real.

## Testes
```sh
cd programa/candidato
python -B -m unittest -v test_ccs_n8n test_server test_learning test_telegram_connector local.test_adapters
python -B -m unittest discover -v -s auditoria
```
28/28 (9 novos + 19 existentes), 6/6 auditoria. Teste HTTP New API local com autenticação e GET real em n8n sintético loopback, offline impede GET, hash/credencial/identidade divergentes recusados, replay idempotente, backup/restore sem overwrite. Não há n8n Docker real nem teste Telegram comprovado, nem migração de experiência local. O corredor original ECO→Node não foi alterado; seus testes pinados separados não foram repetidos. Nenhum instalador/UI homologado. Próximo gate: integração CCS pinada + leitura real autorizada do workflow quando engine e cofre disponíveis.
