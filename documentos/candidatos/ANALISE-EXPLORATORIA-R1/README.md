# NEWAPI — R1 auditoria autonomia exploratória (24/12/2026)

**Origem:** R3 integração c23ce1a51b69853a8c5c3bd618d2968f6c72e4bb e editor 59d151ca5f958c2754785197110db8ea8adc0c89; cópia anterior pinada. Limites 2048 e 8 já existiam nesse arquivo; autoria temporal exata não inferida.

**Alteração:** Capacidade de evidência explicitamente configurável (8.192 padrão; teto de recurso), páginas para todos os eventos incluindo negativos, todas alternativas analisáveis em lotes de até 256, sem chamar handler. Recomendação operacional mantém seu gate, verificador/recibo e anti-replay preservados.

**Limites e pendências:** Grafo em memória, precisa integração a persistência/CLI/HTTP antes de uso permanente; não foi alterado conector real ou contrato de execução. Sem treinamento de holdout.

**Documento correspondente:** 48 - New-API.docx

**Provas:** 8/8; arquivos originais conferidos pelo SHA256 e intactos. Diagnóstico não é homologação operacional, nem autorização para aplicar alterações reais.

Ver proof.json e candidate.diff. A candidata não substitui instalação, banco ou branch principal. Observações, hipóteses, testes e confirmação ficam distintos; nenhuma promoção ou pesos operacionais alterados.
