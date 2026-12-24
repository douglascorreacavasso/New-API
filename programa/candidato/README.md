# New API — Forja Digital · candidato operacional 0.1.0

Idealização: Douglas Corrêa Cavasso. Este candidato executável é separado das 17 telas de referência em `programa/prototipo/`. Não altera o instalador principal, não instala serviço e não executa navegação/comandos no computador.

## Executar localmente

Com Python 3.11+ (só biblioteca padrão), na raiz do checkout:

```text
python -B programa/candidato/server.py
```

Abra a URL **127.0.0.1** exatamente como impressa. Cole na página o token temporário da sessão, sem compartilhá-lo. `Ctrl+C` termina o servidor e descarta toda a fila, eventos, documentos sintéticos e tokens. Não grave a saída do terminal para compartilhamento. Uma bancada vazia não precisa de arquivo pessoal, conta ou acesso a serviço externo.

Opção `--port 8765` para uma porta conhecida. Para diminuir o alcance, `--allow-operation fixture.document.read` (repita a opção por ID). Sem esta opção o token cobre o registro fixo inteiro. Não publique a porta via proxy, túnel ou encaminhamento: o terminal e qualquer processo com acesso autorizado ao token são parte da mesma sessão confiável. O HTTP de loopback não é destinado à rede. Não há criação/importação de adaptadores por usuário, shell, upload, execução de automações, acesso a acervos reais, nem integração viva com o RIP nesta execução. Adaptadores embalados são código confiável, não plugins não confiáveis isolados.

## Fluxo

1. **Capacidades** lista apenas entradas registradas e permitidas; mostra esquema e proveniência.
2. **Contratos** lê OpenAPI 3.1 com JSON Schema tipado (subconjunto usado por esta versão). A API só aceita propriedades declaradas, tipos estritos e limites. Não é um executor de OpenAPI genérico.
3. **Fila** executa uma tarefa por vez. Até oito pendentes, 64 registros lembrados, 128 eventos e 16 conexões ocupadas; efeitos só são confirmados após verificação de cancelamento. Cancelamento em execução é cooperativo; os adaptadores são curtos e não fazem I/O de rede.
4. **Prova**: leia, renomeie e reverta o documento próprio em memória. Rollback compara a última revisão efetiva; não apaga alteração mais recente e não atua em ferramentas externas. Ações anteriores não são reabertas ao reverter uma ação posterior. Para cancelar uma tarefa interativa, use o lote sintético com `steps: 80`.
5. **Eventos** mantêm só sequência, transição, ID da operação e ID aleatório da tarefa; nenhum conteúdo de entrada/resultado, token, traceback ou caminho. Resultados ficam visíveis ao token da mesma sessão enquanto retidos, por isso não forneça dados privados.

| Método | Rota | Resultado |
|---|---|---|
| GET | `/api/capabilities` | catálogo autorizado |
| GET | `/openapi.json` | contrato descobrível da sessão |
| POST | `/api/jobs` | aceita `{"operation":"fixture.document.read","input":{}}` |
| GET / DELETE | `/api/jobs/{id}` | consulta / cancela |
| POST | `/api/jobs/{id}/rollback` | tenta reverter a fixture, corpo `{}` |
| GET | `/api/events` | eventos sanitizados |

Toda rota acima requer `Authorization: Bearer <token>`. Para POST, use `Content-Type: application/json`. Interface e scripts são servidos pelo mesmo servidor, sem dependências externas, sem CORS e com política restrita para páginas e recursos. Host errado, origem externa, nomes livres, propriedades desconhecidas e JSON ambíguo não entram na fila. A aplicação não lê históricos, bases produtivas ou instalações do usuário.

## Validação reproduzível

```text
cd programa/candidato
python -B -m unittest -v test_server test_learning
python -B -m unittest discover -v -s auditoria
```

A CI roda esses testes no Linux e no Windows. A verificação por navegador não equivale à homologação de instalador ou perfil do Windows. O ícone, instalador e atualizador do protótipo oficial não são substituídos. Fechar o candidato é suficiente para desfazer seu estado local; para voltar ao desenho anterior, volte à branch principal sem aproveitar dados de sessão.

### Auxiliares: o que foi verificado

- [HIP, MOTRIZ e MRCF](local/README.md): quatro consultas a **recibos fixos** produzidos em testes locais. O retorno declara `fresh:false`. Na execução da API não há leitura de instalações, reprodução dos motores, abertura de aplicações nem acionamento de MRCF. O rótulo `mrcf.native.triage` identifica prova do validador de envelope, não execução do motor nativo.
- `learning.contracts.demo` treina/consulta um grafo estatístico **somente sobre fixture em memória e sintética**; não dispara nenhuma tarefa. Em holdout, 279/320 resultados positivos vs. 182/320 do agregador e 279/320 do especialista de pré-condição. Sob deriva adversa, 66/320 vs. 168/320 do agregador; não promove. Contexto desconhecido abstém. É demonstração, não inferência de ganho no RIP real.
- Prova separada do [MNEMOS](https://github.com/douglascorreacavasso/MNEMOS-Motor-de-Aprendizado-Cont-nuo/blob/d647f3024962686d57d00c4e1a635a774af4e355/mnemos/grafo_contextual.py): a função original `importar_contexto` verificou três fixtures técnicas em banco descartável, deduplicou as três no replay e recusou dois contaminantes (feature idêntica entre partições e rótulo como feature). Isso testa contrato e separação de dados, não autenticidade do recibo, treino neural ou integração viva. Passport SHA-256 `cf6a28823b0d248a6dda025bf3c9d92f85ec5e20437a9dd19aa6850814499524`. Código de MNEMOS não é redistribuído nem exigido como dependência.

### Candidato Windows

A CI usa PyInstaller 6.16.0 e Inno Setup (compilador com assinatura válida) para gerar um instalador sem assinatura Authenticode do projeto. Instala somente para o usuário, com atalho e ícone próprios, sem serviço, acesso administrativo ou abertura automática do navegador. Só use um artefato se o job de compilação e instalação de teste estiver verde, com SHA-256 compatível. O teste usa runner descartável: não instala na máquina de Douglas nem valida SmartScreen, uso manual ou atualização em equipamento independente. O candidato usa instalação lado a lado, sem atualizador de rede. Para atualizar experimentalmente, encerre somente o candidato e use um instalador candidato novo comprovado. Para voltar, desinstale o candidato e mantenha a versão principal intacta.
