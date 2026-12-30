# Limitações e evolução do Surf Score

## Limitações conhecidas

- A nota usa previsões de modelo em células oceânicas, não medições da arrebentação na praia. A resolução, a célula efetiva e o modelo informado pela API limitam a precisão local.
- A orientação cadastrada da costa é aproximada. Ela simplifica a exposição de cada praia e não representa recifes, bancos de areia, abrigos ou variações ao longo da orla.
- Os pesos e limites aprovados definem um perfil intermediário inicial. A aprovação dos parâmetros não demonstra que eles descrevem bem cada praia ou preferência de surfista.
- Altura total da onda e altura da ondulação são relacionadas; somar seus componentes pode dar influência duplicada ao tamanho.
- Ondulação secundária não participa da primeira versão. Sua disponibilidade também varia conforme o modelo.
- A nota depende de todas as seis entradas aprovadas. Dados incompletos resultam em nota nula, reduzindo a cobertura e podendo deixar praias fora de um ranking.
- A direção é tratada como ângulo circular e a convenção de origem da API precisa ser preservada. Simplificações do setor offshore/onshore podem não refletir o vento sentido no pico.
- Uma nota 10 significa compatibilidade com o perfil codificado, não condição universalmente perfeita ou garantia de ondas surfáveis.

## Validação prática necessária

Antes de usar a nota como orientação operacional, comparar previsões com observações datadas e identificadas por praia. Registrar condição observada, fonte/observador, altura e qualidade percebidas quando disponíveis, além dos dados previstos correspondentes. Avaliar cobertura, diferenças entre nota e avaliação local, erros por praia e desempenho em diferentes condições. Não ajustar pesos ou limites sem documentar a evidência e aprovar a mudança.

## Critérios para evoluir

1. Reunir observações locais comparáveis para cada praia e horário, incluindo registros de condições ruins e boas.
2. Medir cobertura e erro separadamente por praia e por faixa de condição; não esconder casos sem dados.
3. Verificar se altura total e swell duplicam o efeito do tamanho antes de adicionar novas parcelas.
4. Considerar ondulação secundária ou novas variáveis somente após confirmar disponibilidade, unidade, qualidade e ganho prático.
5. Versionar cada conjunto de pesos e limites junto da execução analítica para que notas históricas permaneçam reproduzíveis.
6. Documentar aprovação e impacto de qualquer alteração antes de publicá-la como perfil operacional.
