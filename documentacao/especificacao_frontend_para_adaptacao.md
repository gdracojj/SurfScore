# Guia do frontend SurfScore para adaptação

Este documento descreve a interface atual para que outra IA possa propor e implementar uma nova versão visual sem perder o contrato com o backend.

## Objetivo e identidade visual

O SurfScore ajuda a comparar previsões de surfe em oito praias do Rio de Janeiro e municípios próximos. A marca visível é **SurfScore**. O Surf Score é calculado pelo sistema na escala aprovada de 0 a 10; a interface deve exibir a nota recebida, sem recalcular pesos ou limiares.

A direção visual atual usa azul marinho escuro nas páginas, conteúdo compacto, cartões com contraste alto e realces azuis e amarelos. A página inicial tem fotografias locais de surfe na área da praia em destaque, com sobreposição escura para manter textos legíveis. No ranking, a opção “Ondas animadas” apresenta uma crista de onda de surf cuja escala vertical acompanha a altura prevista. As fontes Anybody e Familjen são servidas localmente. As animações devem respeitar `prefers-reduced-motion`.

## Arquivos e implementação atual

- `codigo/aplicacao/servidor_local.py`: servidor HTTP local, leitura do MySQL, montagem de HTML, CSS e tratamento das rotas.
- `codigo/aplicacao/recursos/onda_tubo_verde.jpeg`, `surfista_onda_azul.jpeg` e `onda_por_do_sol.avif`: imagens fornecidas pelo usuário e servidas localmente.
- `codigo/aplicacao/recursos/fonte_anybody.woff2` e `fonte_familjen.woff2`: fontes do design novo, acompanhadas dos arquivos de licença.
- `codigo/analise/calculadora_surf_score.py` e `codigo/analise/rankeador_praias.py`: cálculo e ordenação consumidos pela interface.
- `docker-compose.yml`: publica a aplicação em `127.0.0.1:8765` e inicia o banco junto dela.

O HTML e o CSS são gerados pelo próprio servidor com a biblioteca padrão do Python. A tela não depende de JavaScript nem de fontes, imagens ou serviços externos: fotos e fontes ficam no pacote local. Os dados vêm do MySQL; não há uma API JSON intermediária.

## Rotas e comportamento

| Rota | Comportamento |
|---|---|
| `GET /` | Mostra a praia com maior Surf Score na hora prevista atual. Exibe horário local, praia, nota, onda, ondulação, período e dados meteorológicos. Sem previsão para a hora atual, explica a situação e oferece a coleta. |
| `GET /ranking` | Mostra todas as praias disponíveis na hora prevista atual e detalhes da praia escolhida. |
| `GET /ranking?praia=S001&visualizacao=ondas` | Exemplo com uma praia selecionada e modo de onda animada. Modos aceitos: `lista` e `ondas`. |
| `GET /historico?praia=S001` | Mostra até 50 registros de coletas anteriores para a praia escolhida. |
| `POST /coletar` | Executa a coleta completa de forma síncrona e retorna à tela inicial com o estado da execução. |
| `GET /recursos/{nome}` | Serve somente imagens e fontes locais explicitamente permitidas pelo servidor. |

Os cartões de previsão usam o fuso local `America/Sao_Paulo`; as datas de coleta do histórico também são convertidas para esse fuso. O ranking mantém todas as praias disponíveis na hora atual; clicar em uma praia atualiza o cartão de detalhes. A navegação atual tem **Hoje**, **Ranking** e **Histórico**.

## Dados disponíveis na interface

O servidor consulta a execução encerrada mais recente com estado `sucesso` ou `parcial` e junta `tratado_previsao_maritima` a `tratado_dimensao_ponto`. Os campos usados são:

- identificação e cadastro: `id_ponto`, `nome_ponto`, `municipio`, `orientacao_costa`;
- previsão: `previsto_em`, `altura_onda_m`, `direcao_onda_graus`, `periodo_onda_s`;
- ondulação: `altura_ondulacao_m`, `direcao_ondulacao_graus`, `periodo_ondulacao_s`;
- meteorologia: `velocidade_vento_10m_kmh`, `direcao_vento_10m_graus`, `rajadas_vento_10m_kmh`, `temperatura_2m_c` e `precipitacao_mm`;
- resultado analítico: `nota_surfe_0_10` e `posicao_ranking`, calculados pelos módulos de análise existentes.

Valores nulos aparecem como `—`. Uma coleta parcial deve continuar identificável e seus campos ausentes não devem ser preenchidos com valores inventados.

## Contrato e segurança para a adaptação

Preserve as rotas e o fluxo de coleta acima. Use nomes e dados vindos do servidor, escape qualquer conteúdo dinâmico inserido em HTML e mantenha o filtro de praia restrito aos pontos cadastrados. A lista de arquivos visuais deve continuar fixa; não aceite um caminho de arquivo arbitrário pela URL. Mantenha os cabeçalhos de segurança em `ManipuladorLocal.responder`, permitindo imagens e fontes somente da origem local (`img-src 'self'`, `font-src 'self'`). Não exponha credenciais nem altere o banco ou as regras do Surf Score como parte de uma mudança visual.

Inclua estados de carregamento ou ausência de dados sem simular previsões. Em telas estreitas, reorganize o ranking e o cartão em uma coluna e mantenha navegação por teclado, rótulos acessíveis e contraste legível sobre as fotografias.

## Verificação sugerida para a versão adaptada

Depois da integração, confirme que `/`, `/ranking`, `/ranking?visualizacao=ondas`, `/historico`, as três imagens e as duas fontes carregam; que a coleta ainda pode ser iniciada por `POST /coletar`; e que o desenho da onda varia com a altura prevista. A validação estática pode usar `python -m py_compile codigo/aplicacao/servidor_local.py` e `docker compose config --quiet`.
