# Arquitetura do SurfScore

## Visão geral

O pipeline SurfScore coleta previsões da API Marinha para cada ponto ativo, preserva cada resposta e execução e prepara as informações em três camadas lógicas dentro do banco MySQL `surfscore`.

```text
API Marinha da Open-Meteo            API Meteorológica da Open-Meteo
          |
          v
Coleta Python -----> bruto_execucao_coleta
          |
          +---------> bruto_resposta_maritima (JSON original)
          |
          +---------> bruto_resposta_meteorologica (JSON original)
                              |
                              v
                 tratado_previsao_maritima
                              |
                              v
                    Consultas analíticas
```

As variáveis meteorológicas são alinhadas por praia e horário previsto e gravadas nas colunas meteorológicas de `tratado_previsao_maritima`.

O cliente meteorológico consulta cada ponto ativo e preserva respostas HTTP em `bruto_resposta_meteorologica`. Se o corpo não for JSON, `resposta_original_json` recebe um envelope com `tipo_payload`, `tipo_conteudo` e `corpo_original_textual`, mantendo o status HTTP e o texto recebido. Falhas de transporte sem status ficam no resultado do coletor para atualização dos metadados da execução.

As séries meteorológicas são expandidas e alinhadas às marinhas por `id_ponto`, `id_execucao_previsao` e `previsto_em`. A junção mantém todas as linhas marinhas e deixa medidas meteorológicas nulas quando não há horário correspondente.

A validação meteorológica confere unidades, presença e comprimento dos arrays, fuso UTC e coordenadas efetivas. A API usa a seleção automática padrão Best Match, sem enviar `models=auto`; quando a API não informa os modelos componentes, o SurfScore mantém essa limitação explícita e conserva o payload original.

## Camadas

### Bruta

Preserva cada resposta em JSON. Para um corpo JSON, guarda o payload; para um corpo não JSON, guarda um envelope com o texto e o tipo de conteúdo originais. Cada registro identifica praia, execução, horário de coleta e status HTTP. Respostas com erro também ficam registradas. Nenhuma resposta será sobrescrita por execução posterior.

### Tratada (equivalente à camada Silver)

Expande séries horárias em registros tabulares; padroniza horários em UTC e unidades; preserva ausências como `NULL`; valida tipos; e registra inconsistências. Sua unicidade é uma praia, um horário previsto e uma execução.

Quando uma variável horária vier ausente ou nula, a transformação mantém `NULL` na coluna correspondente. Não interpola nem substitui valores ausentes por zero. Para variáveis adicionais, mantém a chave de origem no JSON e representa valores ausentes como `null`.

A validação da camada Tratada verifica timestamps, tipos numéricos e limites físicos gerais: medidas de altura e período não podem ser negativas, e direções devem ficar entre 0° e 360°. As inconsistências são devolvidas com índice da linha, campo, valor e motivo; a validação não corrige nem descarta os dados.

A unicidade da previsão segue o grão `(id_ponto, previsto_em, id_execucao_previsao)`. Repetições com conteúdo idêntico são reduzidas a uma linha; se a mesma chave tiver valores conflitantes, a transformação falha para impedir uma escolha silenciosa.

A persistência usa SQL parametrizado e transação em lote. Conflitos com uma chave já gravada são operações sem efeito, mantendo o registro anterior; horários são enviados ao MySQL como `DATETIME` em UTC e variáveis adicionais como JSON.

O verificador de qualidade devolve quantidade de linhas, ausências por variável, estado geral e inconsistências detalhadas. Ele expõe contagens e problemas observados sem estabelecer limites de aceitação nem alterar as previsões.

### Analítica (equivalente à camada Gold)

Consolida por praia, horário previsto e execução, preservando versões históricas. O cálculo aprovado produz `nota_surfe_0_10`, combinando altura total da onda, altura/período/direção da ondulação e vento. Se faltar uma entrada necessária, a nota fica nula.

O ranking é calculado separadamente por execução e horário previsto. Empates compartilham a posição; notas nulas ficam sem posição e não alteram a posição das notas disponíveis.

As janelas reúnem horários consecutivos com nota positiva, ou seja, acima da regra aprovada de mar flat. Elas resumem duração e notas mínima, média e máxima; não classificam uma janela como boa sem outro limiar aprovado.

O resumo diário usa o grão praia, execução e data UTC. Registra quantidade de horários, cobertura de notas, mínimo, média, máximo e horário da maior nota; empates no máximo escolhem o horário mais cedo.

As limitações do modelo e os critérios de evolução estão em [limitações e evolução](limitacoes_e_evolucao.md). A validação prática por praia ainda depende de observações locais comparáveis.

## Persistência inicial

Tabelas do modelo inicial:

- `tratado_dimensao_ponto`
- `bruto_execucao_coleta`
- `bruto_resposta_maritima`
- `tratado_previsao_maritima`

A tabela `bruto_resposta_meteorologica` será criada na etapa 06, junto à integração da API Meteorológica, para preservar também as respostas originais dessa fonte.

`tratado_previsao_maritima` terá colunas tipadas para as variáveis principais e meteorológicas. Variáveis marinhas adicionais ficarão em `variaveis_adicionais` (`JSON`). A API Meteorológica preencherá suas colunas somente depois da etapa 06; até lá elas serão anuláveis. O esquema físico e as regras de integridade estão descritos no [modelo relacional](modelo_relacional.md).

O banco `surfscore` usa uma única base e três camadas lógicas identificadas pelos prefixos `bruto_`, `tratado_` e `analitico_`. No MySQL, `SCHEMA` é sinônimo de `DATABASE`; portanto, os prefixos nomeiam as camadas dentro do mesmo banco.

## Qualidade e proveniência

- Registrar início, fim, resultado, parâmetros e identificador UUID de cada execução.
- Preservar respostas originais, status HTTP e histórico de previsões.
- Guardar a origem/modelo informado pela API quando disponível.
- Distinguir previsão modelada de observação local da arrebentação.
- Registrar coordenadas solicitadas e coordenadas efetivas da célula retornada.
- Tratar falhas por praia sem perder o estado geral da execução.

## Organização dos arquivos

```text
configuracao/     cadastro dos pontos e configurações
dados/            dados locais nas camadas bruta, tratada e analítica
banco/            definições, migrações e consultas SQL
codigo/           coleta, transformação, análise e utilitários Python
testes/           testes automatizados
cadernos/         exploração e prototipação
documentacao/     arquitetura, modelo relacional, fontes, padrões, decisões e roadmap
```
