# Mini-BIM — mesa declarativa FORJA / ANF R1

Candidata opt-in do New API; não altera a main, o BIM original, NERAEL ou qualquer instalação. Não é um agente operacional: não controla mouse, teclado, câmera, voz, programas, arquivos do usuário, ou rede externa. Não é a FORJA original, e não reivindica integrar seu código. É prova de roteiro que poderá orientar a evolução.

UI construída primeiro; seis papéis declarativos (Analista, Arquiteto, ANF, Forja, Lab e Qualifica), Gerente, Guarda de Beco e MAR. O gerente escolhe um papel a partir de uma tarefa tipada. O ANF converte alerta sem caso em tarefa de revisão. Guarda devolve eco/sem resposta para revisão; máximo duas tentativas adicionais e abstenção depois. Caso sem capacidade ou sem caso/alerta não executa. Qualifica exige 3/3 gates críticos; 50% só permite observação, não promove nada. MAR pontua 1 quando a fixture cumpre todo o contrato, 0,5 observação e 0 abstenção, sem alterar pesos ou simular aprendizado.

## Prova A/B antecipada

Contrato e fixtures congelados antes do roteador ([ca9e747](https://github.com/douglascorreacavasso/New-API/commit/ca9e7478aa590701fec597501f0e8a031b05ab23)). Baseline **explicitamente ingênuo** (caso presente → qualifica; ausente → abstém), não é o BIM original. Resultado nas 12 fixtures autorais: baseline 4/12, candidato 12/12; conjunto sintético antecipado, sem alegação de generalização. Núcleo 60/60: hashes, esquema, limite, revisão, rollback em memória, origem HTTP, PACTO estático, ausência de promoção.

PACTO real é validado por pin de blob e avalia somente os descritores estáticos de contrato da mesa. Sem autoridade/licença homologada, a produção se abstém. Recibo vincula input, contrato, código e PACTO SHA256; resultado qualificado atualiza apenas candidato temporário em memória e negativos/observação não o substituem. Sem autoexecução, rede externa ou persistência de decisões.

CI inicial 51323411806: 60/60 núcleo; instalação do Playwright Python 1.51.1 indisponível, browser não executado. Corrigido pin 1.51.0, sem alterar função testada. A instalação foi exclusivamente no runner descartável GitHub, não no PC de Douglas.

## Reprodução

Com Python já disponível e o arquivo autoral pacto.py do commit MOTRIZ f45c321d0f52a65fa420fc2e84634b5d180f49d1, execute de checkout autorizado:

```sh
python -B programa/mini-bim/route.py --pacto-file /caminho/pacto.py --port 8771
```

Abra http://127.0.0.1:8771 e escolha uma fixture. A página estática sem servidor é uma prévia e não dispara a prova. No servidor local só os recursos da mesa estão disponíveis; o portal e a Máquina têm seu próprio endereço. Encerrar Ctrl+C. Rollback: manter base anterior (main não alterada); nenhuma instalação criada.

## Prova final (CI real)

[Execução 51323495252](https://github.com/douglascorreacavasso/New-API/actions/runs/51323495252) verde no commit eb67d58e19250925024a520812fb06bacae09882: 60/60 núcleo reiterados e 9/9 Chromium (conexão, alerta tipado, revisão, seis papéis, bloqueio crítico, recibo, export habilitado, responsividade e zero erros de página). [Artefato](https://github.com/douglascorreacavasso/New-API/actions/runs/51323495252/artifacts/17656474881), 485982 bytes, SHA256 5d9055c078eb637a588c80889a53971d886ba0fe2c7ceff85491ab52c6928eb8: resultados JSON e quatro capturas Chromium de tarefa, papéis, recibo e mobile. Não se alega avaliação visual pericial das capturas. Leitura Git pós-publicação confirma as fontes HTML, CSS e Python exatas. O protótipo da Máquina anterior está preservado.
