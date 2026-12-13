# Cria API (i25) · pesquisa para o desenho V2

*Pesquisa feita pelo Claude em 16/11/2026 (busca na internet). Os textos abaixo são resumo com palavras próprias; números de terceiros vêm das fontes citadas e devem ser conferidos na origem antes de virar decisão.*

## 1. Captura de tráfego só do programa escolhido

- **mitmproxy, modo local** — desde a versão 10.2 o mitmproxy captura só um processo no Windows (`--mode local:CIS.exe` ou por PID), usando um redirecionador com WinDivert que precisa de administrador. Isso resolve o pior achado da bancada: **não precisa mexer no proxy do Windows inteiro**. Há relatos de processos que não são capturados (ex.: node), por isso a tela mostra "o que não foi capturado".
  - https://docs.mitmproxy.org/stable/concepts/modes/
  - https://mitmproxy.org/posts/local-capture/windows/
- **HTTP Toolkit** — interceptação "por alvo" (um navegador, um terminal, um processo Node/Python, um celular), código aberto, com recurso pago à parte. Referência de interface para "capturar só o que interessa".
  - https://httptoolkit.com/
  - https://github.com/httptoolkit/httptoolkit
- **mitmproxy2swagger** (desenho antigo) — transforma um fluxo capturado em OpenAPI; o problema é que lê um arquivo bruto já gravado. No V2 a lógica dele é refeita dentro da captura, na memória.
  - https://github.com/alufers/mitmproxy2swagger

## 2. Descobrir a API pelo uso

- **Akita (comprada pela Postman em 2023)** — observa o tráfego por eBPF, de fora do programa, e monta um mapa da API sem mudar código. Prova que "descobrir a API observando" é um produto real; mas é nuvem e Linux.
  - https://blog.postman.com/postman-acquires-akita-for-automated-api-observability/
  - https://devops.com/postman-acquires-akita-software-to-gain-api-observability/
- **Optic** — gerava e atualizava o OpenAPI a partir do tráfego dos testes e comparava versões; segundo relatos, o repositório foi arquivado em 2026 e não há substituto aberto direto para a parte "gerar pelo tráfego". É um espaço vazio que o Cria API ocupa.
  - https://github.com/opticdev/optic
  - https://dev.to/deepaksatyam/optic-is-dead-a-2026-migration-guide-for-openapi-breaking-changes-4go2

## 3. Contrato, versões e mudanças que quebram

- **oasdiff** — compara dois OpenAPI e classifica centenas de tipos de mudança que quebram compatibilidade; saída em texto, JSON, HTML. Referência para a tela Versões (o Cria API faz a comparação pelo grafo e usa o oasdiff só como gabarito externo).
  - https://github.com/oasdiff/oasdiff
  - https://nordicapis.com/using-oasdiff-to-detect-breaking-changes-in-apis/
- **AsyncAPI 3.0** — padrão para descrever canais de eventos (WebSocket, MQTT, SSE). O CIS tem um canal `/eventos`; o contrato V2 tem OpenAPI + AsyncAPI.
  - https://www.asyncapi.com/docs/reference/specification/v3.0.0
- **Pact** — testes de contrato guiados por quem consome a API, com "pode publicar?" antes de mudar. Inspira a regra "testes de versões anteriores ficam travados".
  - https://docs.pact.io/implementation_guides/javascript/docs/consumer
- **Spectral + regras OWASP** — revisor de contrato com regras do OWASP API Top 10; base para os avisos de segurança do contrato e do código gerado.
  - https://github.com/stoplightio/spectral
  - https://github.com/philsturgeon/spectral-owasp-ruleset

## 4. Testes que não testam a si mesmos

- **Schemathesis** — gera milhares de entradas a partir do contrato (limites, vazios, inválidos) e encadeia chamadas (criar → ler → apagar). É o modelo do "entradas novas" da tela Testes: o teste não sai só do tráfego gravado.
  - https://pypi.org/project/schemathesis/
- **Keploy** — grava e repete chamadas reais; marca como "ruído" campos que mudam (data ISO, epoch, UUID, ObjectId) repetindo a chamada e vendo o que difere. É exatamente a correção pedida pela bancada para os testes que falhavam sempre.
  - https://keploy.io/noise-secret-management
  - https://keploy.io/docs/concepts/what-are-keploy-features/

## 5. Imitação (mocks) e simulação de falhas

- **Prism (Stoplight)** — sobe uma imitação a partir do OpenAPI, com exemplos fixos ou gerados pelo formato (JSON Schema Faker). Base do Simulador.
  - https://stoplight.io/open-source/prism
- **WireMock** — grava pedidos reais e vira "stub"; guarda o corpo inteiro, o que é o risco que o Cria API evita (exemplo sintético, nunca o valor real).
  - https://wiremock.org/docs/record-playback/
- **Microsoft Dev Proxy** — simula erros, limite de uso e lentidão (taxa de falha configurável), roda no Windows. Inspira os cenários "CIS lento", "sem memória", "429".
  - https://learn.microsoft.com/microsoft-cloud/dev/dev-proxy/overview
  - https://learn.microsoft.com/microsoft-cloud/dev/dev-proxy/how-to/test-my-app-with-random-errors

## 6. Geração de código sem IA

- **openapi-generator** — gera clientes e servidores a partir do contrato com modelos Mustache fixos, que podem ser trocados. O Cria API segue o mesmo princípio (modelo fixo + contrato), sem modelo de IA escrevendo código, e separa `gerado/` de `seu_codigo/`.
  - https://openapi-generator.tech/docs/templating

## 7. Clientes de API (concorrentes de tela)

- **Bruno** — cliente aberto (MIT), sem conta e sem nuvem, coleções em arquivo de texto que vão para o Git. Mostra que o público quer ferramenta local.
  - https://docs.usebruno.com/v2/introduction/what-is-bruno
- **Hoppscotch** — ecossistema aberto (REST, GraphQL, WebSocket, SSE, MQTT), web/desktop/CLI, auto-hospedável; partes de equipe são pagas.
  - https://docs.hoppscotch.io/documentation/
- **Postman** — o maior; tem recursos de IA (Postbot) que escrevem testes e documentação com modelo externo — por isso o Cria API não usa a Postman como base.

## 8. Dados do domínio

- **Postman, State of the API 2025** (5.700+ pessoas): 93% das equipes usam REST e 33% GraphQL; 82% seguem alguma forma de "API primeiro"; só 24% desenham APIs pensando em agentes de IA; a preocupação nº 1 com agentes é chamada não autorizada ou em excesso (51%).
  - https://www.postman.com/state-of-api
  - https://nordicapis.com/a-deep-dive-into-the-state-of-the-api-2025/
- **OWASP API Security Top 10 (2023)**: autorização por objeto quebrada, autenticação quebrada, autorização por propriedade, consumo sem limite, autorização por função, fluxos sensíveis, SSRF, configuração errada, inventário mal feito, consumo inseguro de APIs. O código gerado nasce com chave, localhost, limite de uso e limite de corpo por causa desta lista; "inventário mal feito" é justamente o que a cobertura e as rotas obsoletas resolvem.
  - https://apisecurity.io/owasp-api-security-top-10/
- **Lei 9.610/98 (direitos autorais), art. 107** — responsabiliza quem altera, suprime ou inutiliza dispositivos técnicos de proteção. Base da trava fixa "não contornar fixação de certificado nem outra proteção".
  - https://www2.camara.leg.br/legin/fed/lei/1998/lei-9610-19-fevereiro-1998-365399-normaatualizada-pl.html

## 9. O que ninguém faz junto (espaço do Cria API)

Nenhuma ferramenta encontrada junta, local e sem IA: (1) captura só do processo escolhido com limpeza na memória, (2) contrato em português editável com "visto X de Y", (3) régua de cobertura pelo código-fonte, (4) testes travados por versão, (5) imitação sintética, (6) geração com separação gerado/à mão e (7) aprendizado em grafo no formato do Nerael. Optic fazia (2)+(4) em parte e foi arquivado; Akita fazia a descoberta, mas na nuvem.
