# Auditoria independente New API
Base oficial e7ce9ea80b6916f9cc2cc60032fb245b926fbb1b: README e 17 telas em programa/prototipo, documentos de arquitetura e MATERIAL_BASE separado. Protótipo usa moldura externa; nenhuma prova de servidor ou instalador operacional na main.

|Motor|Operação própria elegível|Evidência e limite|
|---|---|---|
|HIP|Avaliar resultado declarativo com juiz puro|d8d83b6e158a18a4ab6eff0c13ac06c057d733e6 é referência para observação BMO passiva; não invocar rodarArena, aplicar revisão, nem executar comandos|
|MOTRIZ|Consultar catálogo minimizado ou resumir inventário conhecido|f99cc73568849853fe97b300a52f4841d72515d7 referencia laboratório isolado; não habilita varredura arbitrária, escrita do catálogo nativo ou promoção de candidato a motor|
|MRCF|Validar contrato/relação em artefato sintético com enum explícito|não habilitar enquanto origem, versão, função nativa e fixture reproduzível não estiverem confirmadas|
|Aprendizado New API|Registrar recibo verificado e recomendar em sombra|não executa recomendação; verificador externo precisa vincular todos os campos e política à prova, não aceitar hash fornecido pelo cliente como autenticação|

## Critérios de aceitação
- Transporte loopback estrito, allowlist de operações e schema fechado por versão, limites de tamanho, número de itens e tempo. Sem parâmetros caminho, URL, comando, script ou UI genérica.
- Verificar rejeição sem efeitos para comando/rota desconhecida, campo extra inocente, tipo errado, tamanho fora do limite e versão incompatível. Não retornar caminhos ou traces nativos no erro.
- Depósito de evidência: vincular revisão, operação, condição, candidato, família e resultado a recibo produzido por teste autorizado; negativo observado é resultado, não exceção apagada. Repetição não adiciona peso; divergência não substitui primeiro resultado. Não aceitar recibo sintético como experiência de produção.
- Avaliar famílias inteiras fora do treino, comparar baseline fixo e taxa de cobertura/abstenção; não promover automaticamente. Rollback restaura ranking, sem fazer replay de recibo revogado.
- Prova de integração exige entrada nativa com versão e saída observada; adaptador de fixture, documentação ou análise de catálogo não são prova de integração de programa.
