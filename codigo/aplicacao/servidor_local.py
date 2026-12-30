# Este módulo apresenta o ranking e a previsão de ondas do SurfScore em uma interface local.

from datetime import timedelta
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pandas as pd

from codigo.analise.calculadora_surf_score import adicionar_notas_surfe
from codigo.analise.rankeador_praias import rankear_praias_por_horario
from codigo.coleta.executar_pipeline import executar_pipeline
from codigo.utilitarios.conexao_mysql import abrir_conexao_mysql

# Define a porta interna do contêiner; Docker publica somente em loopback no host.
PORTA = 8765
PASTA_RECURSOS = Path(__file__).resolve().parent / "recursos"
RECURSOS_IMAGEM = {
    "onda_tubo_verde.jpeg": "image/jpeg",
    "surfista_onda_azul.jpeg": "image/jpeg",
    "onda_por_do_sol.avif": "image/avif",
}


# Carrega as previsões da rodada concluída mais recente e os pontos correspondentes.
def carregar_previsoes() -> tuple[pd.DataFrame, dict[str, str] | None]:
    # Abre conexão somente para leitura e usa parâmetros em todas as consultas.
    conexao = abrir_conexao_mysql()
    cursor = conexao.cursor(dictionary=True)
    try:
        # Localiza a execução encerrada mais recente para preservar um recorte coerente.
        cursor.execute(
            """SELECT id_execucao_previsao, estado,
                      estado_fonte_maritima, estado_fonte_meteorologica
               FROM bruto_execucao_coleta
               WHERE finalizada_em IS NOT NULL AND estado IN ('sucesso', 'parcial')
               ORDER BY finalizada_em DESC LIMIT 1"""
        )
        execucao = cursor.fetchone()
        # Informa ausência de coleta sem tentar montar tabelas vazias no navegador.
        if not execucao:
            return pd.DataFrame(), None
        cursor.execute(
            """SELECT p.id_ponto, d.nome_ponto, d.municipio, d.orientacao_costa,
                      p.id_execucao_previsao, p.previsto_em,
                      p.altura_onda_m, p.direcao_onda_graus, p.periodo_onda_s,
                      p.altura_ondulacao_m, p.direcao_ondulacao_graus,
                      p.periodo_ondulacao_s, p.velocidade_vento_10m_kmh,
                      p.direcao_vento_10m_graus, p.rajadas_vento_10m_kmh,
                      p.temperatura_2m_c, p.precipitacao_mm
               FROM tratado_previsao_maritima AS p
               INNER JOIN tratado_dimensao_ponto AS d ON d.id_ponto = p.id_ponto
               WHERE p.id_execucao_previsao = %s
               ORDER BY p.previsto_em, p.id_ponto""",
            (execucao["id_execucao_previsao"],),
        )
        linhas = cursor.fetchall()
        # Converte resultados nomeados em quadro para os cálculos aprovados.
        return pd.DataFrame(linhas), execucao
    finally:
        # Fecha cursor e conexão também quando a leitura falha.
        cursor.close()
        conexao.close()


# Escapa valores exibidos e formata nulos sem inventar uma medida.
def formatar_valor(valor: object, unidade: str = "") -> str:
    # Apresenta campos ausentes de modo explícito.
    if pd.isna(valor):
        return "—"
    # Formata números com uma casa decimal e protege texto contra HTML.
    if isinstance(valor, (int, float)):
        return escape(f"{valor:.1f}{unidade}")
    return escape(str(valor))


# Renderiza a página principal com ranking lateral e detalhes da praia selecionada.
def renderizar_pagina(
    filtro_praia: str = "", horizonte: int = 24, visualizacao: str = "lista", aviso: str = ""
) -> str:
    # Obtém a rodada salva e orienta o primeiro uso quando ainda não há previsões.
    quadro, execucao = carregar_previsoes()
    if quadro.empty:
        # Mantém o app acessível antes da primeira coleta.
        conteudo = "<section class='vazio'><h2>Ainda não há previsões</h2><p>Use o botão abaixo para coletar previsões públicas das APIs.</p></section><form method='post' action='/coletar'><button>Coletar previsões agora</button></form>"
        return pagina_base(conteudo, aviso)

    # Calcula notas e posições com os parâmetros aprovados por praia.
    orientacoes = dict(zip(quadro["id_ponto"], quadro["orientacao_costa"], strict=False))
    quadro["previsto_em"] = pd.to_datetime(quadro["previsto_em"], utc=True)
    pontuado = rankear_praias_por_horario(adicionar_notas_surfe(quadro, orientacoes))
    agora = pd.Timestamp.now(tz="UTC")
    limite = agora + timedelta(hours=horizonte)
    janela = pontuado[(pontuado["previsto_em"] >= agora) & (pontuado["previsto_em"] <= limite)].copy()

    # Exibe estado da rodada e explica dados que podem faltar em coletas parciais.
    estado_execucao = escape(str(execucao["estado"]))
    estado_maritimo = escape(str(execucao["estado_fonte_maritima"]))
    estado_meteorologico = escape(str(execucao["estado_fonte_meteorologica"] or "não executada"))
    aviso_parcial = ""
    if execucao["estado"] != "sucesso":
        # Informa que uma fonte ausente pode deixar medidas indisponíveis.
        aviso_parcial = "<p class='aviso'>Coleta parcial: algumas medidas ou notas podem estar indisponíveis.</p>"

    # Prepara controles com opções vindas do cadastro da própria base.
    opcoes_praia = "<option value=''>Melhor praia do horário</option>"
    for identificador, nome in quadro[["id_ponto", "nome_ponto"]].drop_duplicates().itertuples(index=False, name=None):
        selecionado = " selected" if identificador == filtro_praia else ""
        opcoes_praia += f"<option value='{escape(str(identificador), quote=True)}'{selecionado}>{escape(str(nome))}</option>"
    opcoes_horizonte = ""
    for valor_horizonte in (6, 12, 24, 48):
        # Mantém o horizonte dentro da lista permitida pelo painel.
        selecionado = " selected" if valor_horizonte == horizonte else ""
        opcoes_horizonte += f"<option value='{valor_horizonte}'{selecionado}>{valor_horizonte} horas</option>"

    # Monta o ranking no horário mais próximo disponível em todas as praias.
    ranking_html = "<p>Sem horários disponíveis no horizonte escolhido.</p>"
    detalhes_html = "<section class='cartao vazio'><h2>Sem previsão disponível</h2><p>Escolha outro horizonte ou execute uma nova coleta.</p></section>"
    if not janela.empty:
        horario_destaque = janela["previsto_em"].min()
        ranking = janela[janela["previsto_em"] == horario_destaque].sort_values(
            "nota_surfe_0_10", ascending=False, na_position="last"
        )
        # Usa a primeira colocada como padrão ou mantém a praia escolhida pelo usuário.
        praia_disponivel = ranking[ranking["id_ponto"] == filtro_praia]
        selecionada = praia_disponivel.iloc[0] if not praia_disponivel.empty else ranking.iloc[0]
        itens = ""
        for linha in ranking.itertuples():
            # Faz cada praia do ranking abrir seus próprios detalhes.
            ativo = " ativa" if linha.id_ponto == selecionada.id_ponto else ""
            itens += (
                f"<li class='item-ranking{ativo}'><span class='posicao'>{formatar_valor(linha.posicao_ranking)}</span>"
                f"<a href='/ranking?praia={escape(str(linha.id_ponto), quote=True)}&horas={horizonte}&visualizacao={visualizacao}'>"
                f"<strong>{escape(str(linha.nome_ponto))}</strong><small>{escape(str(linha.municipio))}</small></a>"
                f"<b>{formatar_valor(linha.nota_surfe_0_10)}/10</b>"
                f"<small class='medida'>onda {formatar_valor(linha.altura_onda_m, ' m')} · período {formatar_valor(linha.periodo_ondulacao_s, ' s')}</small></li>"
            )
        ranking_html = f"<p class='sub'>Melhor onda · {horario_destaque.strftime('%d/%m %H:%M')} UTC</p><ol class='ranking'>{itens}</ol>"

        # Limita a escala visual e deriva a altura do desenho da onda prevista.
        nota = max(0.0, min(10.0, float(selecionada.nota_surfe_0_10))) if pd.notna(selecionada.nota_surfe_0_10) else 0.0
        altura = max(0.0, float(selecionada.altura_onda_m)) if pd.notna(selecionada.altura_onda_m) else 0.0
        escala_visual = max(0.35, min(1.1, 0.35 + altura * 0.22))
        gauge = round(nota * 10)
        dados_vento = (
            f"<div><span>Vento</span><strong>{formatar_valor(selecionada.velocidade_vento_10m_kmh, ' km/h')}</strong><small>direção {formatar_valor(selecionada.direcao_vento_10m_graus, '°')}</small></div>"
            f"<div><span>Rajadas</span><strong>{formatar_valor(selecionada.rajadas_vento_10m_kmh, ' km/h')}</strong></div>"
            f"<div><span>Temperatura</span><strong>{formatar_valor(selecionada.temperatura_2m_c, ' °C')}</strong></div>"
            f"<div><span>Chuva</span><strong>{formatar_valor(selecionada.precipitacao_mm, ' mm')}</strong></div>"
        )
        # Alterna o foco entre condições e animação, mantendo a mesma praia selecionada.
        if visualizacao == "ondas":
            painel = (
                f"<div class='onda-animada' style='--escala:{escala_visual:.2f}' role='img' aria-label='Visualização animada da altura prevista de {formatar_valor(altura, ' metros')}'>"
                "<svg viewBox='0 0 900 260' preserveAspectRatio='none' aria-hidden='true'><path class='linha-onda' d='M0 250 L0 235 L260 225 L545 38 L585 52 L625 101 L600 128 L568 92 L550 153 L510 203 L555 212 L635 235 L900 235 L900 260 L0 260 Z'/></svg>"
                f"<span class='medida-onda'>{formatar_valor(altura, ' m')} <small>altura de onda prevista</small></span></div>"
                f"<div class='dados-meteo'>{dados_vento}</div>"
            )
        else:
            painel = (
                f"<div class='cartao-condicoes'><div class='medidor' style='--nota:{gauge}'><strong>{formatar_valor(nota)}</strong><small>/10</small></div>"
                f"<div class='metricas'><div><span>Onda</span><strong>{formatar_valor(altura, ' m')}</strong></div>"
                f"<div><span>Ondulação</span><strong>{formatar_valor(selecionada.altura_ondulacao_m, ' m')}</strong></div>"
                f"<div><span>Período</span><strong>{formatar_valor(selecionada.periodo_ondulacao_s, ' s')}</strong></div>"
                f"<div><span>Direção</span><strong>{formatar_valor(selecionada.direcao_ondulacao_graus, '°')}</strong></div></div></div>"
                f"<div class='dados-meteo'>{dados_vento}</div>"
            )
        detalhes_html = (
            f"<section class='cartao destaque'><div class='titulo-praia'><div><p class='etiqueta'>Praia em destaque</p>"
            f"<h2>{escape(str(selecionada.nome_ponto))}</h2><p class='sub'>{escape(str(selecionada.municipio))} · {horario_destaque.strftime('%d/%m %H:%M')} UTC</p></div>"
            f"<nav class='alternador' aria-label='Visualização'><a class='{'' if visualizacao == 'ondas' else 'ativa'}' href='/ranking?praia={escape(str(selecionada.id_ponto), quote=True)}&horas={horizonte}&visualizacao=lista'>Condições</a>"
            f"<a class='{ 'ativa' if visualizacao == 'ondas' else '' }' href='/ranking?praia={escape(str(selecionada.id_ponto), quote=True)}&horas={horizonte}&visualizacao=ondas'>Ondas animadas</a></nav></div>"
            f"{painel}<p class='nota'>Visualização de previsão de modelo. A animação representa a altura total de onda e não uma medição local.</p></section>"
        )

    # Exibe a execução, os filtros, o ranking e os detalhes da praia em uma página.
    corpo = (
        f"{aviso_parcial}<header class='topo'><a class='marca' href='/'><span class='simbolo'>≈</span> SurfScore</a>"
        f"<nav class='navegacao'><a href='/'>Hoje</a><a class='ativa' href='/ranking'>Ranking</a></nav>"
        f"<span>Ondas e condições para surfe · Rio de Janeiro</span><form method='post' action='/coletar'><button>Atualizar previsões</button></form></header>"
        f"<section class='cabecalho'><div><p class='etiqueta'>Ranking das praias</p><h1>Encontre sua próxima onda</h1>"
        f"<p class='sub'>Execução {escape(str(execucao['id_execucao_previsao']))} · {estado_execucao} · marinha {estado_maritimo} · meteorologia {estado_meteorologico}</p></div>"
        f"<form method='get' class='filtros'><label>Praia<select name='praia'>{opcoes_praia}</select></label><label>Previsão<select name='horas'>{opcoes_horizonte}</select></label><input type='hidden' name='visualizacao' value='{escape(visualizacao, quote=True)}'><button>Aplicar</button></form></section>"
        f"<div class='painel'><aside class='cartao lateral'><h2>Ranking das praias</h2>{ranking_html}</aside><div>{detalhes_html}</div></div>"
        f"<p class='nota rodape'>Surf Score de 0 a 10, calculado com altura, período e direção das ondas e ondulações, vento e orientação da costa. Previsões podem divergir das condições locais.</p>"
    )
    return pagina_base(corpo, aviso)


# Apresenta a melhor condição prevista para o dia e resume os dados meteorológicos.
def renderizar_inicio(aviso: str = "") -> str:
    # Obtém previsões recentes e orienta a primeira coleta quando não há dados.
    quadro, execucao = carregar_previsoes()
    if quadro.empty:
        # Mantém a tela inicial útil antes da primeira execução do pipeline.
        conteudo = "<section class='vazio'><h1>Encontre sua próxima onda</h1><p>Faça uma coleta para ver a melhor condição prevista para hoje.</p><form method='post' action='/coletar'><button>Coletar previsões agora</button></form></section>"
        return pagina_base(conteudo, aviso)

    # Calcula notas e limita a busca até o fim do dia no fuso local do Rio.
    orientacoes = dict(zip(quadro["id_ponto"], quadro["orientacao_costa"], strict=False))
    quadro["previsto_em"] = pd.to_datetime(quadro["previsto_em"], utc=True)
    pontuado = rankear_praias_por_horario(adicionar_notas_surfe(quadro, orientacoes))
    agora_utc = pd.Timestamp.now(tz="UTC")
    fim_do_dia_utc = (pd.Timestamp.now(tz="America/Sao_Paulo").normalize() + pd.Timedelta(days=1)).tz_convert("UTC")
    opcoes_hoje = pontuado[(pontuado["previsto_em"] >= agora_utc) & (pontuado["previsto_em"] < fim_do_dia_utc)]
    # Mostra o próximo horário quando a previsão para hoje está vazia.
    if opcoes_hoje.empty:
        opcoes_hoje = pontuado[pontuado["previsto_em"] >= agora_utc]
    if opcoes_hoje.empty:
        # Explica ausência sem calcular uma nota fora do horizonte disponível.
        conteudo = "<section class='vazio'><h1>Encontre sua próxima onda</h1><p>Não há horários futuros nesta execução. Atualize as previsões para consultar novos dados.</p><form method='post' action='/coletar'><button>Atualizar previsões</button></form></section>"
        return pagina_base(conteudo, aviso)

    # Escolhe a maior nota prevista e mostra o horário no fuso do Rio de Janeiro.
    melhor = opcoes_hoje.sort_values("nota_surfe_0_10", ascending=False, na_position="last").iloc[0]
    horario = melhor["previsto_em"].tz_convert("America/Sao_Paulo")
    meteorologia = (
        f"<div><span>Ondulação</span><strong>{formatar_valor(melhor['altura_ondulacao_m'], ' m')}</strong></div>"
        f"<div><span>Período</span><strong>{formatar_valor(melhor['periodo_ondulacao_s'], ' s')}</strong></div>"
        f"<div><span>Vento</span><strong>{formatar_valor(melhor['velocidade_vento_10m_kmh'], ' km/h')}</strong><small>direção {formatar_valor(melhor['direcao_vento_10m_graus'], '°')}</small></div>"
        f"<div><span>Rajadas</span><strong>{formatar_valor(melhor['rajadas_vento_10m_kmh'], ' km/h')}</strong></div>"
        f"<div><span>Temperatura</span><strong>{formatar_valor(melhor['temperatura_2m_c'], ' °C')}</strong></div>"
        f"<div><span>Precipitação</span><strong>{formatar_valor(melhor['precipitacao_mm'], ' mm')}</strong></div>"
    )
    corpo = (
        "<header class='topo'><a class='marca' href='/'><span class='simbolo'>≈</span> SurfScore</a>"
        "<nav class='navegacao'><a class='ativa' href='/'>Hoje</a><a href='/ranking'>Ranking</a></nav>"
        f"<span>Previsão para o Rio de Janeiro · estado {escape(str(execucao['estado']))}</span><form method='post' action='/coletar'><button>Atualizar previsões</button></form></header>"
        f"<section class='home-intro'><p class='etiqueta'>Melhor condição de hoje</p><h1>Encontre sua próxima onda</h1>"
        f"<p>Previsão para {horario.strftime('%H:%M')} em {escape(str(melhor.nome_ponto))}, {escape(str(melhor.municipio))}.</p></section>"
        "<section class='home-hero'><div class='fundo-foto foto-onda-verde' aria-hidden='true'></div><div class='fundo-foto foto-onda-azul' aria-hidden='true'></div><div class='fundo-foto foto-por-do-sol' aria-hidden='true'></div>"
        f"<div class='hero-destaque'><p class='etiqueta'>Praia em destaque</p><h2>{escape(str(melhor.nome_ponto))}</h2>"
        f"<p>{escape(str(melhor.municipio))} · hoje às {horario.strftime('%H:%M')}</p><div class='hero-nota'>{formatar_valor(melhor.nota_surfe_0_10)}<small>/10 · Surf Score</small></div>"
        f"<a class='botao-claro' href='/ranking?praia={escape(str(melhor.id_ponto), quote=True)}'>Ver no ranking</a></div>"
        f"<div class='hero-onda' role='img' aria-label='Altura prevista da onda: {formatar_valor(melhor.altura_onda_m, ' metros')}'><span>〰</span><small>onda prevista</small><strong>{formatar_valor(melhor.altura_onda_m, ' m')}</strong></div></section>"
        f"<section class='cartao resumo-hoje'><h2>Condições previstas</h2><div class='dados-meteo'>{meteorologia}</div></section>"
        "<p class='nota'>Previsão de modelo para planejamento; as condições reais podem variar localmente.</p>"
    )
    return pagina_base(corpo, aviso)


# Envolve o conteúdo em uma página sem scripts, fontes ou recursos remotos.
def pagina_base(conteudo: str, aviso: str = "") -> str:
    # Escapa avisos antes de interpolá-los no documento.
    mensagem = f"<p class='aviso'>{escape(aviso)}</p>" if aviso else ""
    return f"""<!doctype html><html lang='pt-BR'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>SurfScore · melhores ondas</title><style>
    :root{{--azul:#e8f2fa;--azul-claro:#123754;--agua:#42aee8;--fundo:#061a2e;--texto:#edf5fc;--muted:#a8bed1}}*{{box-sizing:border-box}}body{{margin:0;background:var(--fundo);color:var(--texto);font:14px/1.45 system-ui,sans-serif}}main{{max-width:1120px;margin:auto;padding:14px 20px 42px}}.topo{{display:flex;align-items:center;gap:18px;justify-content:space-between;border-bottom:1px solid #183650;padding:4px 0 13px;color:var(--muted);font-size:.8rem}}.marca{{display:flex;align-items:center;gap:8px;color:var(--azul);font-weight:850;text-decoration:none;font-size:1.2rem}}.navegacao{{display:flex;gap:5px}}.navegacao a{{text-decoration:none;color:#b7cadb;font-size:.74rem;font-weight:700;padding:7px 10px;border-radius:7px}}.navegacao a.ativa{{background:#123b5a;color:#eaf6ff}}.simbolo{{display:grid;place-items:center;width:32px;height:32px;background:#d7ebff;border-radius:50%;color:#f1a600;font-size:1.8rem;line-height:1}}h1{{font-size:clamp(1.8rem,4vw,3rem);line-height:1.05;margin:5px 0}}h2{{margin:0;font-size:1.08rem}}.etiqueta{{text-transform:uppercase;letter-spacing:.1em;color:#62bdf1;font-weight:750;font-size:.68rem;margin:0 0 6px}}.sub,.nota{{color:var(--muted);font-size:.83rem;margin:6px 0}}.cabecalho{{display:flex;align-items:end;justify-content:space-between;gap:24px;padding:25px 0 15px}}.filtros,.topo form{{display:flex;align-items:end;gap:8px;flex-wrap:wrap}}label{{font-size:.72rem;font-weight:700;display:grid;gap:4px}}select,button{{font:inherit;border:1px solid #c4d4e2;border-radius:8px;padding:9px 11px;background:white;color:var(--texto)}}button{{background:#efab13;color:#172e45;border-color:#efab13;font-weight:750;cursor:pointer}}.painel{{display:grid;grid-template-columns:minmax(310px,.85fr) minmax(0,1.5fr);gap:16px;align-items:start}}.cartao{{background:#0b2946;border:1px solid #173d5c;border-radius:13px;padding:15px;box-shadow:0 8px 24px #020d1b35}}.ranking{{list-style:none;padding:0;margin:12px 0 0;display:grid;gap:7px;max-height:650px;overflow:auto}}.item-ranking{{display:grid;grid-template-columns:29px minmax(0,1fr) auto;gap:3px 9px;align-items:center;padding:9px;border:1px solid transparent;border-radius:10px;background:#0f3452}}.item-ranking.ativa{{background:#15486b;border-color:#2b82b5}}.item-ranking a{{display:grid;text-decoration:none;color:inherit;min-width:0}}.item-ranking a strong{{font-size:.84rem}}.item-ranking a small,.medida{{font-size:.68rem;color:var(--muted)}}.item-ranking b{{color:#7fd0ff;font-size:.8rem}}.posicao{{display:grid;place-items:center;border-radius:50%;background:#1886d0;color:white;width:23px;height:23px;font-size:.72rem;font-weight:750}}.medida{{grid-column:2/4}}.titulo-praia{{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:18px}}.titulo-praia h2{{font-size:1.5rem}}.alternador{{display:flex;gap:4px;background:#081e34;padding:4px;border-radius:8px}}.alternador a{{padding:6px 8px;border-radius:6px;text-decoration:none;color:#aec4d7;font-size:.68rem;font-weight:700}}.alternador a.ativa{{background:#1b4c6b;color:#f2f9ff;box-shadow:0 1px 4px #020d1b55}}.cartao-condicoes{{display:grid;grid-template-columns:150px 1fr;gap:20px;align-items:center;padding:8px 0 20px}}.medidor{{width:144px;aspect-ratio:1;border-radius:50%;display:grid;place-content:center;text-align:center;background:conic-gradient(#efa900 calc(var(--nota)*1%),#e3edf5 0);position:relative}}.medidor:before{{content:'';position:absolute;inset:12px;border-radius:50%;background:#09223a}}.medidor strong,.medidor small{{position:relative;z-index:1}}.medidor strong{{font-size:2.7rem;line-height:1}}.medidor small{{font-size:.75rem;color:var(--muted)}}.metricas{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}}.metricas div,.dados-meteo div{{display:grid;gap:2px}}.metricas span,.dados-meteo span{{font-size:.7rem;color:var(--muted)}}.metricas strong{{font-size:1.15rem}}.dados-meteo{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px;border-top:1px solid #e5edf3;padding-top:15px}}.dados-meteo div{{background:#10314e;padding:9px;border-radius:8px}}.dados-meteo strong{{font-size:.9rem}}.dados-meteo small{{font-size:.68rem;color:var(--muted)}}.home-intro{{padding:24px 6px 15px}}.home-intro h1{{max-width:650px}}.home-intro>p:last-child{{color:var(--muted)}}.home-hero{{min-height:230px;position:relative;isolation:isolate;display:grid;grid-template-columns:1.15fr .85fr;align-items:center;gap:18px;overflow:hidden;border-radius:15px;padding:24px;color:white;background:#08233d}}.fundo-foto{{position:absolute;z-index:-2;inset:0;background-size:cover;background-position:center;opacity:0;animation-duration:24s;animation-timing-function:linear;animation-iteration-count:infinite}}.foto-onda-verde{{background-image:url('/recursos/onda_tubo_verde.jpeg');animation-name:foto-um}}.foto-onda-azul{{background-image:url('/recursos/surfista_onda_azul.jpeg');animation-name:foto-dois}}.foto-por-do-sol{{background-image:url('/recursos/onda_por_do_sol.avif');animation-name:foto-tres}}.home-hero:before{{content:'';position:absolute;z-index:-1;inset:0;background:linear-gradient(90deg,#03182bea 0%,#04213ac7 43%,#05244055 100%)}}@keyframes foto-um{{0%,29%{{opacity:1}}34%,96%{{opacity:0}}100%{{opacity:1}}}}@keyframes foto-dois{{0%,30%{{opacity:0}}35%,62%{{opacity:1}}68%,100%{{opacity:0}}}}@keyframes foto-tres{{0%,63%{{opacity:0}}69%,95%{{opacity:1}}100%{{opacity:0}}}}.home-hero .etiqueta{{color:#92dcf5}}.home-hero h2{{font-size:2rem}}.home-hero p{{color:#d4e9f5}}.hero-nota{{font-size:3.8rem;font-weight:850;line-height:1;margin:12px 0}}.hero-nota small{{display:block;font-size:.8rem;font-weight:600}}.botao-claro{{display:inline-block;padding:9px 12px;border-radius:8px;background:white;color:#0a4165;text-decoration:none;font-weight:750;font-size:.82rem}}.hero-onda{{min-height:165px;position:relative;z-index:1;display:grid;align-content:center;justify-items:center;border:1px solid #ffffff50;border-radius:12px;background:linear-gradient(145deg,#06213cb8,#0a5270a3);color:#f5fbff;backdrop-filter:blur(2px)}}.hero-onda span{{font-size:5rem;line-height:1;color:white;text-shadow:0 5px 0 #1886bd}}.hero-onda small{{font-weight:700}}.hero-onda strong{{font-size:2.2rem}}.resumo-hoje{{margin-top:16px}}.onda-animada{{height:185px;position:relative;overflow:hidden;border-radius:10px;background:linear-gradient(180deg,#b8e7ff 0%,#73badc 55%,#12668f 56%,#07395e 100%);margin:5px 0 14px}}.onda-animada svg{{position:absolute;inset:0;width:100%;height:100%;transform:scaleY(var(--escala));transform-origin:center bottom;animation:mar 5s ease-in-out infinite alternate}}.linha-onda{{fill:#087db3}}.medida-onda{{position:absolute;top:12px;left:14px;color:#073656;font-size:1.35rem;font-weight:850}}.medida-onda small{{display:block;font-size:.68rem;font-weight:600}}@keyframes mar{{from{{transform:scaleY(var(--escala)) translateX(-5px)}}to{{transform:scaleY(var(--escala)) translateX(5px)}}}}.nota{{margin-top:16px}}.rodape{{padding-top:8px}}.aviso{{background:#fff2d2;border:1px solid #f1d68d;padding:11px;border-radius:8px}}.vazio{{padding:15px}}@media(max-width:760px){{main{{padding:14px}}.topo{{flex-wrap:wrap}}.topo>span{{display:none}}.cabecalho{{align-items:start;flex-direction:column}}.painel{{grid-template-columns:1fr}}.ranking{{max-height:400px}}.home-hero{{grid-template-columns:1fr;padding:20px}}.hero-onda{{min-height:135px}}}}@media(max-width:480px){{.titulo-praia{{align-items:start;flex-direction:column}}.cartao-condicoes{{grid-template-columns:1fr;justify-items:center}}.metricas{{width:100%}}.dados-meteo{{grid-template-columns:repeat(2,1fr)}}}}@media(prefers-reduced-motion:reduce){{.onda-animada svg,.fundo-foto{{animation:none}}.foto-onda-verde{{opacity:1}}.foto-onda-azul,.foto-por-do-sol{{opacity:0}}}}
    </style><main>{mensagem}{conteudo}</main></html>"""


# Atende somente a interface HTTP local e protege cabeçalhos e métodos aceitos.
class ManipuladorLocal(BaseHTTPRequestHandler):
    # Restringe leituras ao painel e limita filtros a valores conhecidos.
    def do_GET(self) -> None:
        # Rejeita caminhos desconhecidos sem revelar arquivos do servidor.
        caminho = urlsplit(self.path).path
        # Serve somente imagens explicitamente cadastradas no dicionário local.
        if caminho.startswith("/recursos/"):
            self.responder_recurso(caminho)
            return
        if caminho not in ("/", "/ranking"):
            self.send_error(404)
            return
        # Abre a melhor condição do dia na raiz da aplicação.
        if caminho == "/":
            self.responder(renderizar_inicio())
            return
        parametros = parse_qs(urlsplit(self.path).query)
        praia = parametros.get("praia", [""])[0]
        visualizacao = parametros.get("visualizacao", ["lista"])[0]
        # Aceita somente os modos que a própria interface oferece.
        if visualizacao not in ("lista", "ondas"):
            visualizacao = "lista"
        try:
            # Aceita somente os horizontes exibidos no formulário.
            horas_solicitadas = int(parametros.get("horas", ["24"])[0])
            if horas_solicitadas not in (6, 12, 24, 48):
                horas_solicitadas = 24
        except ValueError:
            # Usa o horizonte padrão quando a entrada não é numérica.
            horas_solicitadas = 24
        self.responder(renderizar_pagina(praia, horas_solicitadas, visualizacao))

    # Entrega recursos visuais locais sem aceitar caminhos fornecidos pelo navegador.
    def responder_recurso(self, caminho: str) -> None:
        # Restringe a leitura aos nomes declarados e evita traversal de diretórios.
        nome_recurso = caminho.removeprefix("/recursos/")
        if nome_recurso not in RECURSOS_IMAGEM:
            self.send_error(404)
            return
        try:
            # Lê apenas o arquivo local associado ao nome previamente validado.
            corpo = (PASTA_RECURSOS / nome_recurso).read_bytes()
        except OSError:
            # Retorna 404 se o recurso esperado não estiver disponível no pacote.
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", RECURSOS_IMAGEM[nome_recurso])
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Cache-Control", "public, max-age=86400")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(corpo)

    # Dispara coleta manual local e retorna ao painel após finalizar o pipeline.
    def do_POST(self) -> None:
        # Aceita apenas a rota de atualização de dados.
        if urlsplit(self.path).path != "/coletar":
            self.send_error(404)
            return
        # Verifica host local para não aceitar requisições encaminhadas externamente.
        if self.headers.get("Host", "").split(":", 1)[0] not in ("localhost", "127.0.0.1"):
            self.send_error(403)
            return
        try:
            # Executa a coleta completa usando as fontes públicas já configuradas.
            resultado = executar_pipeline()
            if resultado["estado"] == "sucesso":
                # Confirma que as duas fontes foram gravadas com sucesso.
                mensagem = "Coleta concluída; os dados foram atualizados."
            else:
                # Sinaliza conclusão parcial e mantém as medidas disponíveis na tela.
                mensagem = "Coleta parcial registrada. Consulte o estado de cada fonte e os campos disponíveis."
            pagina = renderizar_inicio(mensagem)
        except Exception:
            # Mantém detalhes internos nos logs do contêiner e informa falha genérica.
            self.log_error("Falha ao atualizar previsões")
            pagina = renderizar_inicio("A coleta falhou. O painel mantém a última execução com dados disponíveis; consulte os registros do contêiner.")
        self.responder(pagina)

    # Envia HTML com cabeçalhos que restringem conteúdo e incorporação.
    def responder(self, conteudo: str) -> None:
        # Codifica saída textual e define cabeçalhos de segurança do painel local.
        corpo = conteudo.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Content-Security-Policy", "default-src 'none'; img-src 'self'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(corpo)


# Inicia servidor em rede interna do contêiner; Compose limita publicação ao host local.
def main() -> None:
    # Cria servidor concorrente para que consultas não bloqueiem atualizações simultâneas.
    servidor = ThreadingHTTPServer(("0.0.0.0", PORTA), ManipuladorLocal)
    print(f"SurfScore disponível na porta local {PORTA}", flush=True)
    servidor.serve_forever()


# Executa servidor somente quando este módulo é iniciado como aplicação.
if __name__ == "__main__":
    # Mantém o servidor ativo até seu encerramento pelo operador.
    main()
