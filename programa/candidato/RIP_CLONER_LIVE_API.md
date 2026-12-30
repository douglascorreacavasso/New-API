# RIP Cloner por New API (candidata)

Reutiliza `LocalServer` Forja Digital da própria New API, sem modificar as operações antes existentes. A sessão efêmera oferece exclusivamente `rip.cloner.report`; token local e escopo, contrato OpenAPI, fila e recibo correlacionado. Encerra a sessão após a consulta, não abre navegador nem serviço persistente.

O adaptador local verifica pins do Node e módulo RIP Alpha10 instalado, chama exclusivamente `createCloner().report` em subprocesso fixo, sem shell ou IPC do renderer. Aceita no máximo 64 entradas de nome **relativo** e tamanho, sem bytes de arquivo, caminho absoluto, travessia, nomes protegidos ou campos extra. O código nativo não abre os arquivos do inventário; a saída expõe esquema/contagens/plataforma/confiança, não nomes ou dados pessoais. Recibo fresh indica execução atual da função, não certifica origem dos metadados fornecidos.

`from rip_cloner_api import report`; `report([{"path":"fixture.exe","size":100}])`. O retorno é nativo quanto à estrutura `rip-clone-report/1`, com `newapi_receipt` e `admitted_for_development:false`. Solicitação MegaVisi fase1 tem ID fixo. Não gera o aplicativo, não cria um projeto, não executa fontes, não instala, não exclui; uma missão de desenvolvimento RIP precisa de uma capacidade nativa separada, escopo explícito e validação de entrega.

8/8 testes Windows: execução real metadata fixture, token, operação desconhecida, DTO extra, cancelamento, caminho protegido/absoluto/travessia, pin, escopo e recibos distintos. Sem dados do inventário e sem evidência privada publicados. O pin do runtime corresponde à candidata R461; atualizações exigem homologar e conferir novas versões. O cliente local roda apenas no contexto autorizado de BIM, sem porta persistente.
