# SurfScore

O SurfScore coleta previsões marinhas e meteorológicas para oito praias do litoral do Rio de Janeiro, preserva as respostas por execução em MySQL, transforma séries horárias e calcula uma nota de condição para surfe. O projeto é um protótipo local de engenharia de dados; a previsão é saída de modelo e não observação da arrebentação no pico.

## Escopo atual

- Cadastro de oito pontos, com origem das coordenadas e referências para orientação da costa em [`configuracao/pontos.json`](configuracao/pontos.json).
- Coleta das APIs Marinha e Meteorológica da Open-Meteo, com uma UUID compartilhada por rodada.
- Camada Bruta para metadados da execução e respostas das duas fontes; camada Tratada com séries horárias em UTC.
- Cálculo em memória do Surf Score aprovado de 0 a 10, ranking por horário, janelas de condição e resumo diário.
- Aplicação HTTP local e ambiente Docker Compose com MySQL.

A camada Analítica ainda não é persistida em tabelas `analitico_`. Automação recorrente, validação prática das notas com observações locais, suíte automatizada abrangente e CI também permanecem pendentes. A auditoria em [`documentacao/relatorio_para_revisao_externa.md`](documentacao/relatorio_para_revisao_externa.md) detalha evidências, escolhas, lacunas e riscos.

## Tecnologias

Python, Requests, Pandas, MySQL 8.4 no Compose (o modelo requer MySQL 8.0.16 ou superior), Docker e Docker Compose. Dependências Python estão fixadas em [`requirements.txt`](requirements.txt).

## Executar localmente com Docker

1. Copie `.env.example` para `.env` e defina senhas locais para `MYSQL_PASSWORD` e `MYSQL_ROOT_PASSWORD`.
2. Inicie os serviços:

   ```bash
   docker compose up --build
   ```

3. Acesse `http://127.0.0.1:8765`. Use **Atualizar previsões** para iniciar uma rodada e aguarde a coleta terminar.
4. Para interromper os serviços, use `docker compose down`.

As portas do MySQL e da aplicação são publicadas apenas no loopback do host. O Compose executa os SQLs de inicialização quando cria um volume MySQL vazio; alterações posteriores nos arquivos SQL não migram automaticamente um volume já inicializado. Não remova o volume para aplicar mudanças de esquema sem preservar os dados. A aplicação usa o usuário `surfscore_app`; os privilégios são definidos na migração correspondente.

## Executar a coleta sem Compose

Com Python e MySQL disponíveis, crie e ative um ambiente virtual, instale as dependências e configure as variáveis de conexão descritas em `.env.example` no ambiente do processo:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m codigo.coleta.executar_pipeline
```

No Windows, ative o ambiente por `.venv\\Scripts\\Activate.ps1`. O comando de coleta imprime a UUID da execução, o estado e a quantidade persistida na camada Tratada. A configuração do esquema e o cadastro inicial de pontos estão em `banco/definicoes/` e as chaves, índices, restrições e privilégios em `banco/migracoes/`.

## Arquitetura resumida

```text
configuracao/pontos.json
        |
        +--> API Marinha --------> bruto_resposta_maritima ----+
        +--> API Meteorológica --> bruto_resposta_meteorologica +--> normalização/alinhamento
        +--> UUID/estado --------> bruto_execucao_coleta -------+          |
                                                                  tratado_previsao_maritima
                                                                          |
                                                        Surf Score e ranking em memória
                                                                          |
                                                               aplicação HTTP local
```

As camadas são lógicas dentro de um único banco `surfscore`: `bruto_` preserva respostas e execução, `tratado_` contém observações horárias tabulares, e `analitico_` é o prefixo reservado para resultados analíticos futuros. A UUID distingue previsões de rodadas diferentes. A chave única Tratada é `(id_ponto, previsto_em, id_execucao_previsao)`, permitindo histórico e reprocessamento idempotente dentro da mesma execução.

## Surf Score

A nota final usa escala de 0 a 10 e os pesos aprovados: 25 para altura total da onda e 15 para cada um dos componentes altura, período e direção da ondulação, velocidade do vento e direção do vento. A nota exige os seis valores necessários; ausência resulta em nota nula, não em zero. Zero é reservado à condição flat conforme a regra aprovada. As faixas, perfil, tratamento angular e hipóteses estão em [`documentacao/proposta_surf_score.md`](documentacao/proposta_surf_score.md). A implementação não torna a nota uma observação nem comprova a qualidade local sem validação prática.

## Documentação

- [`documentacao/arquitetura.md`](documentacao/arquitetura.md): fluxo, fronteiras das camadas e proveniência.
- [`documentacao/modelo_relacional.md`](documentacao/modelo_relacional.md): tabelas, grãos, chaves, índices e restrições.
- [`documentacao/decisoes_de_modelagem.md`](documentacao/decisoes_de_modelagem.md): decisões aprovadas e razões.
- [`documentacao/fontes_de_dados.md`](documentacao/fontes_de_dados.md): variáveis de origem, mapeamentos e unidades.
- [`documentacao/relatorio_para_revisao_externa.md`](documentacao/relatorio_para_revisao_externa.md): auditoria técnica detalhada da árvore presente.
- [`documentacao/roadmap.md`](documentacao/roadmap.md): etapas e pendências do projeto.

## Limites conhecidos

As coordenadas de cadastro vêm de estações oficiais de amostragem de água e não garantem representar o pico. Cada API pode retornar célula efetiva diferente; a resolução espacial e a seleção automática de modelo limitam comparações finas entre praias. As fontes podem falhar de forma independente, gerando execução parcial e medidas meteorológicas ausentes. O aplicativo é local e acionado manualmente; não há garantia de disponibilidade ou coleta recorrente.
