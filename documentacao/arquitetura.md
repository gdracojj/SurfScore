# Arquitetura do SurfScore

## Visão geral

O SurfScore coleta previsões marinhas e meteorológicas para pontos cadastrados, preserva execução e respostas em um único MySQL `surfscore`, transforma as séries horárias e oferece análises em uma aplicação local. As camadas são lógicas: `bruto_` para respostas e execuções, `tratado_` para dados tabulares, e `analitico_` como prefixo reservado. Hoje os resultados analíticos são calculados em memória e não há tabelas `analitico_`.

```text
configuracao/pontos.json
       |                         |
 API Marinha              API Meteorológica
       |                         |
       +------ UUID da rodada ---+
                    |
       bruto_execucao_coleta e respostas Brutas
                    |
       leitores e normalizadores Python/Pandas
                    |
       junção por ponto, UUID e horário UTC
                    |
       tratado_previsao_maritima
                    |
       Surf Score/ranking em memória
                    |
       aplicação HTTP local
```

## Fluxo de execução

1. O cadastro ativo é carregado de `configuracao/pontos.json` e os parâmetros são formados por ponto e fonte.
2. Uma UUID identifica a rodada compartilhada pelas chamadas marinha e meteorológica. Os metadados registram início/fim, parâmetros, estado geral e estado por fonte.
3. Os clientes consultam cada API com timeout e tentativas configuradas. Respostas HTTP, inclusive respostas de erro, são encaminhadas à Bruta; falhas de transporte sem status ficam no resultado da coleta e afetam o estado da execução.
4. As respostas persistidas são lidas da Bruta. Os normalizadores expandem os arrays horários, mapeiam campos de origem em inglês para nomes internos em português e convertem timestamps para UTC.
5. As séries meteorológicas são alinhadas à série marinha por `id_ponto`, `id_execucao_previsao` e `previsto_em`. A junção mantém as linhas marinhas e deixa medidas meteorológicas nulas quando não existe horário correspondente.
6. A qualidade verifica estrutura e plausibilidade física geral. A persistência Tratada impede duplicação do grão praia, horário previsto e execução.
7. A aplicação lê uma execução utilizável e calcula nota e ranking durante a leitura. O cálculo não cria snapshot persistido na camada Analítica.

## Bruta

`bruto_execucao_coleta` registra a rodada e os estados independentes das fontes. `bruto_resposta_maritima` e `bruto_resposta_meteorologica` guardam ponto, execução, número da tentativa, horário de coleta, status HTTP e corpo. Corpos JSON são preservados como payload; corpos não JSON recebem envelope textual com tipo de conteúdo. Respostas com erro HTTP não são descartadas.

A unicidade por `(id_execucao_previsao, id_ponto, numero_tentativa)` torna regravações da mesma tentativa idempotentes. A preservação ocorre antes da transformação e usa transação do persistidor. Uma falha de transporte sem status não se converte em linha de resposta; seu diagnóstico individual não tem tabela própria.

## Tratada

`tratado_previsao_maritima` guarda uma linha por praia, horário previsto e UUID. Os timestamps são normalizados em UTC e as medidas usam unidades explícitas nos nomes. Variáveis ausentes permanecem `NULL`; não são interpoladas nem convertidas em zero. Os extras marinhos sem coluna tipada ficam em `variaveis_adicionais` JSON com as chaves de origem.

As cinco colunas meteorológicas estão disponíveis como campos tipados. A API Meteorológica já é coletada e alinhada, mas ausência da resposta ou de um timestamp correspondente continua representada por `NULL`. A restrição `UNIQUE (id_ponto, previsto_em, id_execucao_previsao)` define o grão e impede duplicidade dentro de uma rodada.

O verificador retorna contagem, ausências e inconsistências sem modificar valores. A validação de plausibilidade geral não determina qualidade de surfe. Quando há linhas repetidas com mesma chave e valores conflitantes, a transformação deve falhar em vez de escolher um valor silenciosamente.

## Analítica

Os módulos de análise calculam Surf Score 0–10, ranking por horário, janelas contíguas e resumo diário em memória. Pesos e faixas aprovados estão em [proposta do Surf Score](proposta_surf_score.md). Se faltar entrada necessária, a nota é nula; os rankings preservam empates e deixam notas ausentes sem posição.

Ainda não existe persistência em tabela `analitico_`. Portanto, as notas não têm snapshot histórico vinculado a uma versão dos parâmetros. A validação prática da nota com observações locais também está pendente. Não interpretar previsão como observação local.

## Banco e implantação

O projeto usa um único banco `surfscore` e tabelas InnoDB. PKs, FKs, unicidades, índices temporais, CHECKs e privilégios estão nos arquivos SQL em `banco/`. MySQL 8.0.16 ou superior é requisito para aplicar CHECK.

O Docker Compose sobe MySQL e aplicação local, espera o healthcheck e publica as portas em loopback. Os scripts SQL são montados para inicialização do container MySQL; o entrypoint os executa ao inicializar um volume vazio, não como migração automática de um volume existente. Não há ainda processo de atualização/versionamento do esquema.

## Proveniência e limites

- A coordenada cadastrada é referência de estação de amostragem do INEA, não necessariamente do pico de surfe.
- Respostas guardam metadados retornados pela API, inclusive coordenadas efetivas quando presentes; células marinhas e meteorológicas não são necessariamente coincidentes.
- A API meteorológica usa a seleção automática padrão. Quando a resposta não identifica seus modelos componentes, o projeto não inventa essa atribuição.
- Previsões dependem de modelos, resolução, coordenadas efetivas e condições locais. A nota é uma composição explicável, mas ainda não foi validada empiricamente por praia.
- Execução parcial é possível quando uma fonte falha; valores indisponíveis permanecem ausentes.

Para o modelo físico, consulte [modelo relacional](modelo_relacional.md); para fontes e mapeamentos, [fontes de dados](fontes_de_dados.md); para riscos e evolução, [auditoria técnica](relatorio_para_revisao_externa.md).
