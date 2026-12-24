# New API / L4-28 — contraprova e candidata R2 de validação numérica

Data: 24/12/2026. Baseline real: New API candidato `candidate/maquina-integracao-r1` commit d20353093bad3a62e15916191325a1e465505647. ECO pin MOTRIZ b7d5206a0f1d61c960220101b72b2efe4ba90fc2; PACTO pin f45c321d0f52a65fa420fc2e84634b5d180f49d1. Os bytes do motor ECO e contrato foram verificados nos respectivos SHA-256 1e6472f392426431f388c0f0b1fdb1ce8bbfdbe93d09870c5796054801f13281 e 9ebe35f0c8e3c0a980f76acb40d48647aaa3927d458fac74bf38d67a0c68811f; PACTO blob SHA1-Git 6621bc5f0822e9a118e0f1ed3d00a7a95c4e060a.

## Resultados observados
- Original: 8/16 verificações aprovadas (dois OverflowError em inteiros extremos, dois erros em cenário inválido direto, duas desconexões HTTP em inteiros extremos, dois tracebacks no worker direto).
- Cópia candidata: 16/16 verificações aprovadas. Entradas fora do limite recusadas antes dos workers, sem alterar último resultado válido, com recibo canônico verificável. Limites válidos e fluxo ECO→Node continuam.
- Regressão preexistente: 21/21 núcleo com HTTP loopback. PACTO permanece abstendo promoção produtiva.
- Executado em Linux cloud isolado com Python 3.12.16 e Node.js 24.24. Não houve acesso externo, instalação, alterações no PC, no GitHub, no NERAEL, no BIM R15 ou branch estável.
- O teste Chromium já aprovado no R1 não foi repetido e não é homologação da candidata R2. CMP real e demais requisitos L4-28 continuam pendentes; nenhuma promoção.

## Reproduzir em cópia descartável
1. Partir do commit d20353093bad3a62e15916191325a1e465505647, nunca de main nem de instalação ativa. Conferir os pins conforme documentação oficial R1 `documentos/MAQUINA-INTEGRACAO-R1.md`.
2. Na raiz da cópia New API aplicar `git apply --check newapi_l4_28_numeric_guard_candidate.patch` e, se corresponder, `git apply newapi_l4_28_numeric_guard_candidate.patch`.
3. Copiar o teste `test_numeric_guard.py` para `programa/integracao/` e, somente em workspace descartável, colocar ECO `motor.py` e `motor.json` em `programa/integracao/eco/` e PACTO `pacto.py` em `programa/integracao/`, com os pins exatos acima. Não copiar bancos, credenciais ou executáveis.
4. Executar `python -B programa/integracao/test_numeric_guard.py --strict`. O script usa a API nativa e localhost; não cria conta, não envia informação a terceiros.
5. Rodar regressão do R1 com o arquivo `test_bridge.py`, conforme documentação. Rejeitar alterações divergentes e não promover automaticamente.
6. Rollback: descartar apenas a cópia de trabalho candidata; preservar código e histórico principais.

Anexos: patch, novo teste estrito e relatórios JSON integrais.
