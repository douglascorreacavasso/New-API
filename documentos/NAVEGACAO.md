# Cria API (i25) · mapa de navegação (TELAS_V2)

*Telas propostas pelo Claude em 16/11/2026. Protótipo de programa do Windows (moldura comum `_MOLDURA_WINDOWS` + `cria.css` próprio), 1440×900, dados de exemplo. Os links foram conferidos por script: nenhum aponta para tela que não existe.*

## Barra de abas (igual em todas as telas)

| Aba | Vai para |
|---|---|
| Início | [tela_01_inicio.html](../programa/prototipo/tela_01_inicio.html) |
| Observar | [tela_03_observar.html](../programa/prototipo/tela_03_observar.html) |
| Rotas | [tela_04_rotas.html](../programa/prototipo/tela_04_rotas.html) |
| Contrato | [tela_05_contrato.html](../programa/prototipo/tela_05_contrato.html) |
| Versões | [tela_06_versoes.html](../programa/prototipo/tela_06_versoes.html) |
| Testes | [tela_07_testes.html](../programa/prototipo/tela_07_testes.html) |
| Simulador | [tela_08_simulador.html](../programa/prototipo/tela_08_simulador.html) |
| Acesso | [tela_09_acesso.html](../programa/prototipo/tela_09_acesso.html) |
| Gerar código | [tela_10_gerar.html](../programa/prototipo/tela_10_gerar.html) |
| Manual | [tela_11_manual.html](../programa/prototipo/tela_11_manual.html) |
| Monitor | [tela_12_monitor.html](../programa/prototipo/tela_12_monitor.html) |
| Universal | [tela_13_universal.html](../programa/prototipo/tela_13_universal.html) |
| Grafo | [tela_14_grafo.html](../programa/prototipo/tela_14_grafo.html) |
| Config. | [tela_15_configuracoes.html](../programa/prototipo/tela_15_configuracoes.html) |
| Ajuda F1 | [tela_16_ajuda.html](../programa/prototipo/tela_16_ajuda.html) |

## Barra lateral (igual em todas as telas)

Nova API (Ctrl+N) → 02 · Observar (F5) → 03 · Rotas → 04 · Testar (F9) → 07 · Gerar → 10 · Entrega → 17 · Grafo → 14 · Ajuda (F1) → 16.

## Rodapé (todas as telas)

**⟲ Devolver a internet ao normal** — ação, não tela: compara o proxy do Windows e os certificados com a foto tirada antes da captura, desfaz qualquer diferença, apaga certificado e chave de captura que tenham sobrado e mostra o resultado em uma frase.

## Caminho principal

`01 Início → 02 Nova API → 03 Observar → 04 Rotas → 05 Contrato → 07 Testes → 10 Gerar → 17 Entrega → 12 Monitor`

Desvios: 02 → 04 ("Só ler o código", sem captura) · 04 → 03 ("Capturar o que falta") · 05 → 06 (versões) · 07 → 08 (simulador) · 12 → 06 (vigia viu mudança) · 13 → 10 (gerar porta universal) · 03 → 01 ("Parar e descartar").

## Tela por tela

| Tela | Botão | Destino / ação |
|---|---|---|
| 01 Início | Nova API | 02 |
| 01 Início | Importar HAR / OpenAPI | 02 (fonte "Importar arquivo") |
| 01 Início | cartão "API do CIS" / "VA" | 04 |
| 01 Início | cartão "Fila de tarefas do Nerael" | 05 (projeto desenhado do zero) |
| 01 Início | links "Rotas", "Versões", "Testes", "Contrato" em "O que precisa de você" | 04, 06, 07, 05 |
| 01 Início | Abrir grafo | 14 |
| 01 Início | Continuar captura do CIS | 03 |
| 01 Início | Monitor das APIs ligadas | 12 |
| 01 Início | API universal (3 programas) | 13 |
| 02 Nova API | 4 cartões de fonte | ação: escolhe a fonte (ler código / observar processo / importar / desenhar) |
| 02 Nova API | caixas de permissão | ação: registra a permissão; "não contornar proteção" é fixo |
| 02 Nova API | Cancelar | 01 |
| 02 Nova API | Testar 10 s e começar | ação: foto do proxy e certificado + teste de 10 s → 03 |
| 02 Nova API | Só ler o código | ação: lê rotas do código → 04 |
| 03 Observar | Parar e ver rotas / Parar agora (faixa vermelha) | ação: para captura, apaga certificado → 04 |
| 03 Observar | Parar e descartar | ação: para e não guarda nada → 01 |
| 04 Rotas | filtros (todas, do doug, terceiros, vistas 1 vez, obsoletas, só no código) | ação: filtra a tabela |
| 04 Rotas | Confirmar / Separar / Renomear {id} | ação: decide o agrupamento (vira episódio douglas_feedback no grafo) |
| 04 Rotas | Capturar o que falta | 03 |
| 04 Rotas | Aceitar lista e abrir contrato | 05 |
| 05 Contrato | Manter obrigatório / Opcional com padrão 0.5 | ação: resolve o conflito (camada do doug) |
| 05 Contrato | Ver versões | 06 |
| 05 Contrato | Testar este contrato | 07 |
| 06 Versões | Aceitar / Recusar / Nova versão v4 | ação: decide cada diferença; nada muda sem decisão |
| 06 Versões | Voltar ao contrato | 05 |
| 07 Testes | Abrir simulador | 08 |
| 07 Testes | Rodar aceite final | 17 |
| 08 Simulador | Desligar | ação: desliga o servidor de imitação |
| 08 Simulador | cenários (normal, lento, sem memória, 429, 401, com estado) | ação: troca o comportamento da imitação |
| 08 Simulador | Arquivo de imitação / Cenários para o Testes | ação: exporta |
| 08 Simulador | Rodar testes contra o simulador | 07 |
| 09 Acesso | Novo marcador / Trocar valor | ação: cofre local (valor nunca mostrado) |
| 09 Acesso | Testar com os marcadores do cofre | 07 |
| 10 Gerar | Onde vai usar? (3 opções) | ação: escolhe a saída |
| 10 Gerar | Ver diferenças | ação: mostra antes/depois de gerado/ (seu_codigo/ nunca tocado) |
| 10 Gerar | Gerar e verificar | ação: gera numa pasta nova, sobe um servidor, roda 61 testes, desliga → 17 |
| 11 Manual | Exportar HTML / PDF | ação: exporta (privado) |
| 11 Manual | Publicar… | ação: pede confirmação escrita e mostra avisos de domínio de terceiro |
| 11 Manual | Pôr o manual no pacote | 10 |
| 12 Monitor | Ver diferença | 06 |
| 13 Universal | Gerar porta universal | 10 |
| 14 Grafo | Ver no contrato / Ver nas rotas | 05 / 04 |
| 15 Config. | Restaurar padrões | ação |
| 15 Config. | Salvar e voltar | 01 |
| 16 Ajuda | coluna "tela" da tabela | 02 a 14 e 17 |
| 17 Entrega | Voltar a Gerar | 10 |
| 17 Entrega | Ver manual | 11 |
| 17 Entrega | Abrir pasta | ação: abre a pasta do pacote no Explorador |
| 17 Entrega | Ligar API e monitorar | ação: liga a API em 127.0.0.1 → 12 |
