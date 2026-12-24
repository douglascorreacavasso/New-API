# CCS / New API — ciclo de vida Docker Desktop + n8n (R1 candidata)
 
Escopo imediato: projeto existente `clima-br-telegram`. Ação de manutenção solicitada pelo usuário, separada de credenciais, compilação, publicação do workflow e ativação Telegram. Não substitui o processo acadêmico e não alega aplicação em produção.
 
## Operações
- `ccs.n8n.lifecycle.preflight` (somente leitura): detecta instalação Windows, consulta Docker Desktop oficial e engine Linux local pinado, inventaria containers e valida ID, digest da imagem local, porta loopback, montagens e conflito de origem. Falha do motor ou inspeção não é ausência.
- `ccs.n8n.lifecycle.apply` (mutação confirmada): apenas a ação exibida, com confirmação explícita e digest do preflight novamente calculado. Abre Docker Desktop somente se estado parado comprovado; inicia por ID imutável; cria somente se inventário completo prova ausência, imagem pinada já local, origens existentes e porta livre. Criação `--pull=never`, nome fixo, montagens bind verificadas. Depois de criar, relê identidade antes de iniciar; após qualquer ação, relê estado e saúde /healthz. Não há exclusão, reset, restart, pull, overwrite ou execução arbitrária.
- Quando Desktop está aberto mas engine indisponível (inclusive Resource Saver/paused), não tenta contornar a identificação. Docker pode responder a listagens sem acordar a VM; não há comando público de wake-only documentado no material consultado. Exibir diagnóstico, abrir destino no próprio Desktop autorizado e repetir somente preflight. Nenhum retry automático após erro ambíguo.
 
### Integração CCS
Em Publicação deste cliente, somente no projeto Clima BR – Telegram: **Diagnosticar Docker/n8n pelo New API** → revisar destino e montagens → autorizar checkbox/confirmar → **Executar ação confirmada**. Estado saudável permite prosseguir para configuração e exportação já existentes. A operação seguinte após abrir Desktop requer nova leitura e confirmação; criar não é consequência automática de falha de leitura. 
O módulo `ccs_n8n_lifecycle.py` deve acompanhar a fonte R3 `server.py` pinada na mesma pasta New API (ou caminho `CCS_NEW_API_LIFECYCLE_SOURCE` com pin idêntico). A fonte R38 usa `CCS_NEW_API_SOURCE`; nenhuma modificação a projeto, autenticação, workflow ou dados estáveis. Não instalamos a candidata no Windows.
 
### Validação em nuvem
- 38/38 testes Python: mock Docker, casos negativos/políticas, comandos gerados em memória, HTTP loopback real da New API (Bearer, escopos, payload fechado, caso de start), normalização de montagens, Resource Saver.
- 6/6 testes bridge CCS → New API por HTTP real sobre mock, incluindo preflight real Linux sem instalação detectada, arquivo pin divergente e projeto diferente bloqueados.
- 8/8 verificações do trecho UI R38 com DOM fixture e ações JS reais (sem browser).
- `node --check automation.js`, Python syntax, sem chamada a Docker real, credenciais, OpenWeather ou Telegram. Não testa runtime Windows ou container de terceiros, não compila EXE.
 
As origens/montagens deste perfil já constam da configuração existente. Não são lidos dados de credenciais. Uma nova instância usa somente imagem local aprovada e dados existentes verificados, mas chaves e configuração de variáveis/credencial precisam de uma etapa separada no CCS/n8n; saúde n8n não prova bot ativo. Generalização de perfis fica para etapa futura.
 
Documentação oficial consultada:
- [Docker Desktop start](https://docs.docker.com/reference/cli/docker/desktop/start/)
- [Docker Desktop status](https://docs.docker.com/reference/cli/docker/desktop/status/)
- [Docker create](https://docs.docker.com/reference/cli/docker/container/create/)
- [Resource Saver](https://docs.docker.com/desktop/use-desktop/resource-saver/)
- [Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/)
