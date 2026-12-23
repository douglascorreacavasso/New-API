# Máquina de Integração — candidato R1 (New API + MOTRIZ)

## Escopo verificado

Interface construída primeiro; cinco mesas Contratos, Grafo, Ponte de Provas, Recibos, Evidência. A página inicial recebeu somente uma ligação opcional; as 17 páginas HTML preexistentes são idênticas por leitura Git antes/depois. A prévia isolada não simula execução nem habilita o botão de prova se o servidor não estiver ativo.

O corredor real é estritamente ECO Python (fonte autoral MOTRIZ 0.1.0) → consumidor Node autoral fixo, usando JSON validado, mm→cm. Entrada sintética 10,20,30,40 mm, média 25 mm, saída 2,5 cm, n=4. PACTO candidato é usado como auditor estático, e se abstém da produção sem autoridade de homologação. Não há execução de código livre, upload, instalação, NERAEL ou acesso remoto. Servidor limitado a 127.0.0.1 com HTTP local, Host/Origin exatos, CSP e tamanho máximo. Negativos explícitos: unidade/schema/pin incorretos e timeout; não avançam o descendente, preservam o último resultado válido em memória e geram recibo. A visualização/recibo não certificam a cadeia L7.

## Prova

- Fonte testada: [98aa35d](https://github.com/douglascorreacavasso/New-API/commit/98aa35daa686af5315cadc8db9d968b1c2915b62).
- [CI real, verde](https://github.com/douglascorreacavasso/New-API/actions/runs/51320480211): 21/21 testes de núcleo + 11/11 testes Chromium. Prova de browser: banner conectado, contrato, cálculo, grafo, recibo, export habilitado, contraprova, cascata, responsividade, controles, sem erros JS.
- [Artefato de evidências](https://github.com/douglascorreacavasso/New-API/actions/runs/51320480211/artifacts/17656563551), 530638 bytes, SHA256 4ba03e3d90577aa805e05a41f81352ae2dcad3f8bbb5432b693e2c59383a2907; contém 4 capturas Chromium e dois relatórios JSON. Capturas produzidas no browser, não revisadas visualmente por perito.
- Recibo repetido de núcleo SHA256 9c800b2e9e36b20351adb3e6dda3e62a7879aa8b9a9a38b9c528270a394bae05.
- Histórico: runner ubuntu-latest incompatível com Playwright pin e teste de espera usando eval bloqueada pela CSP. Correções: runner Ubuntu 24.04 e esperas por locators; não houve relaxamento da proteção.
- Leitura pós-publicação: 7/7 fontes UI/bridge/worker exatas.
- 17 telas HTML originais preservadas, sem alegação de homologação funcional das antigas.

## Como reproduzir sem instalação automática

Com Python 3 e Node disponíveis, fonte autoral ECO adquirida pelo usuário no commit MOTRIZ b7d5206a0f1d61c960220101b72b2efe4ba90fc2, e arquivo pacto.py do candidato f45c321d0f52a65fa420fc2e84634b5d180f49d1:
```sh
python -B programa/integracao/serve.py --eco-root /caminho/motores/eco/0.1.0 --pacto-file /caminho/pacto.py --port 8769
```
Abrir http://127.0.0.1:8769, executar Prova normal e contraprova. Encerrar Ctrl+C. Os pins são verificados pelo corredor. Em GitHub Pages a interface é prévia e não realiza execução local. Rollback: manter a main anterior; candidata não substituída nem instalada. Não conectar a motores de terceiros ou novos contratos sem revisão e testes.
