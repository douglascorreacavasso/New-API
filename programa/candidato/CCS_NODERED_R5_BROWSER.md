# CCS + New API / Node-RED R5 — prova real no Windows

**Candidata experimental; aprovada somente no escopo descrito.** O código de integração CCS R4 e New API R4 permaneceu intacto; R5 acrescenta teste end-to-end no navegador e adaptação da bancada Windows. Não é atualização de executável instalado.

## Evidência reproduzível

- Base CCS: `0ecd573ae5140f900ff96665592dcff03e4cee8b`. Base New API: `6264b582cda628c8186aa68cd6fb7d0147171d4f`.
- Commit de CI efetivamente executado: [ed4dbd28b6bac511d33ea588f6ff30cfb7215a72](https://github.com/douglascorreacavasso/CCS---CRIA-CHAT-STUDIO-V12.3/commit/ed4dbd28b6bac511d33ea588f6ff30cfb7215a72).
- [GitHub Actions 51766853331](https://github.com/douglascorreacavasso/CCS---CRIA-CHAT-STUDIO-V12.3/actions/runs/51766853331): concluído com sucesso no Windows Server 2022, Python 3.12.10, Microsoft Edge Chromium 159.0.4402.55 e Node-RED 5.0.12. Runner standard público; nenhum recurso pago ou computador físico utilizado.
- [Artefato 17841910034](https://github.com/douglascorreacavasso/CCS---CRIA-CHAT-STUDIO-V12.3/actions/runs/51766853331/artifacts/17841910034): 91.800 bytes, SHA256 `82bd2b40ad01c51790c6abd78836db0a902be84b3af98576a677b034d6456a7a`, disponível por 7 dias; contém capturas reais sintéticas da prévia/exportação, arquivo baixado, relatório do navegador e runtime.
- [Recibo permanente dos logs oficiais](https://github.com/douglascorreacavasso/CCS---CRIA-CHAT-STUDIO-V12.3/blob/60bd6dc41349b2864aa17a8e99ceb9cb17971869/documentos/ccs-nodered-r5-browser-receipt.json).
- 3 blobs Git da New API extraídos byte a byte via `git show` e 2 SHA256 LF dos adaptadores conferidos, conforme os pins nativos CCS. Sem mudar arquivos originais ou afrouxar validação.

## 17/17 novos grupos UI em navegador real

Entrada normal: Início → cliente sintético → Mesas do projeto · Chat e integração n8n → Node-RED GET controlado.

1. Controles inicialmente desativados.
2. Lista filtrada por projeto e URL de origem exatos (somente alpha/beta).
3. Prévia de metadados e digest sem fluxo.
4. Confirmação explícita necessária.
5. Mudança de alias invalida prévia e confirmação.
6. Digest diferente para alias diferente.
7. Digest alterado por interceptação de requisição em teste negativo real rejeitado pelo servidor.
8. Alias removido da base de teste após prévia: recusa.
9. Registro com alias duplicado: recusa.
10. Revisão de projeto modificada no servidor de teste após prévia: recusa.
11. Recibo confirma pacote local inativo, não enviado.
12. Download real idêntico ao fluxo publicado R4 e ao recibo New API (11 nós, uma operação HTTP, aba desativada).
13. Mudança de alias invalida download.
14. Projeto apenas de respostas não aceita seletor GET.
15. Controles de R2 e n8n nativos continuam presentes; não foram executados.
16. Zero requisições externas do contexto de página, zero operações de conector externo, zero erros JavaScript de página.
17. Dois arquivos de projeto sintéticos e registro de aliases byte a byte preservados.

19 chamadas HTTP do navegador, limitadas a meta, idioma, abrir projeto, listar, prévia e exportar GET local. SHA256 do arquivo realmente baixado `611dec72e7137050fa99a51e62dd6b4d8e585c5d66f1196a741e68f310326ac2`; digest canônico do fluxo `a7a05763debc039df7ec64637db703405448876d0489e50e30e3b34cd29bef55`.

## Runtime real

O mesmo download executado pela prova R4 em cópia temporária habilitada do Node-RED 5.0.12 no mesmo runner, **22/22 verificações de runtime + 1 verificação de paridade**. Trata-se da mesma bateria de regressão R4, agora sobre download realmente obtido pelo navegador Windows, não 22 funcionalidades novas. 13 GETs observados em mock 127.0.0.1; headers/cookies/token de teste não encaminhados; tratamento de erro, fallback, redirect recusado e timeout, sem `ERR_HTTP_HEADERS_SENT`. SHA256 da saída do conversor `f8a1205b9460fa2411b774261f87234027761002f7ae61294e1db67e70267db5`, idêntica ao R4, formato diferente do JSON baixado com indentação.

## Contraprovas de infraestrutura preservadas

- 51766622631: checkout do New API completo falhou em MAX_PATH antes de rodar o navegador.
- 51766692618: checkout esparso resolvido, SHA256 bruto dos adaptadores divergiu da variante LF; nenhum teste UI.
- 51766772293: working tree ainda convertido; recusado pin Git bruto antes de executar. Correção final extraiu os blobs exatos e conferiu SHA1 Git e SHA256 normalizado conforme regra existente. Nenhuma dessas três rodadas conta como homologação.

## Limites

Nenhuma chave real, perfil privado, serviço externo, Docker, Climex, webhook remoto, credencial Telegram, instalação, deploy ou alteração de main. A prova foi com dados sintéticos e backend local real, não uma validação de produção, Windows físico, pacote EXE, Telegram, estética ou acessibilidade geral, nem dos demais conectores. Não houve mudança de produto porque o R4 passou o novo teste real.
