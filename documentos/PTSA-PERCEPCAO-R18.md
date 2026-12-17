# R18 — cliente de percepção do New-API
Cliente Python operacional independente dos protótipos: OTA 18741, OCROTA 18742, VOTRA 18743. Token explícito, loopback fixo, sem proxy/redirecionamento, limite 4 MiB e validação da resposta. CI inicia os três motores em commits fixados R17 e testa quatro operações reais e token incorreto. Não inicia serviços automaticamente no produto, não registra credenciais e não aciona outros programas. Integração limitada às operações R17. UI, instalador e demais consumidores pendentes. Pinos:
- ota: OTA@e5f7e0cd383f6cbf59611a6964deb6494ff10280
- ocrota: OCROTA@b31a4c45e4b75fd1568526464a8df2dcd46c7337
- votra: VOTRA-Vis-o-ptica-Tridimensional-em-Rob-s-e-Ambientes@ee3fe13d3de5259e7490984628faf72d45967fde
