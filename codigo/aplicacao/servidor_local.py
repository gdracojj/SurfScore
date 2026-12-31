# Este módulo apresenta o ranking e a previsão de ondas do SurfScore em uma interface local.

from decimal import Decimal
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
    "fonte_anybody.woff2": "font/woff2",
    "fonte_familjen.woff2": "font/woff2",
}


# Logo animada: <details> revela o nome com um clique, sem JavaScript (a CSP bloqueia scripts).
LOGO = (
    "<details class='marca'><summary aria-label='SurfScore: mostrar ou ocultar o nome'>"
    "<svg viewBox='0 0 48 48' aria-hidden='true'><path class='logo-onda' "
    "d='M-48 34Q-36 26 -24 34T0 34T24 34T48 34T72 34T96 34V48H-48Z'/>"
    "<path class='logo-crista' d='M7 33C16 31 21 22 30 10C39 10 45 17 44 27C40 20 34 18 30 21C26 27 31 33 42 33Z'/></svg>"
    "</summary><span class='logo-nome'>SurfScore</span></details>"
)

# Estilos da logo ficam fora da f-string da página para dispensar chaves duplicadas.
CSS_LOGO = """
.marca{display:flex;align-items:center;gap:10px;color:var(--azul);font-family:Anybody,sans-serif;font-stretch:125%;font-weight:800;font-size:1.2rem}
.marca summary{list-style:none;cursor:pointer;width:44px;height:44px;border-radius:6px;overflow:hidden;background:#efab13}
.marca summary::-webkit-details-marker{display:none}
.marca summary:focus-visible{outline:3px solid #7fd0ff;outline-offset:3px}
.marca svg{display:block;width:100%;height:100%}
.logo-onda{fill:#0b4f7d;animation:logo-mar 2.4s linear infinite}
.logo-crista{fill:#061a2e;transform-origin:50% 75%;animation:logo-crista 2.4s ease-in-out infinite}
.marca summary:hover .logo-crista{animation-duration:1.2s}
.marca[open] .logo-nome{animation:logo-nome .45s cubic-bezier(.2,.8,.2,1)}
@keyframes logo-mar{to{transform:translateX(48px)}}
@keyframes logo-crista{0%,100%{transform:translate(-2px,2px) rotate(-5deg)}50%{transform:translate(1px,-1px) rotate(4deg)}}
@keyframes logo-nome{from{opacity:0;transform:translateX(-12px);clip-path:inset(0 100% 0 0)}to{opacity:1;transform:none;clip-path:inset(0)}}
@media(prefers-reduced-motion:reduce){.logo-onda,.logo-crista,.marca .logo-nome{animation:none!important}}
"""


# Carrega as previsões da rodada concluída mais recente e os pontos correspondentes.
def carregar_previsoes() -> tuple[pd.DataFrame, dict[str, str] | None]:
    # Abre conexão somente para leitura e usa parâmetros em todas as consultas.
    conexao = abrir_conexao_mysql()
    cursor = conexao.cursor(dictionary=True)
    try:
        # Localiza a execução encerrada mais recente para preservar um recorte coerente.
        cursor.execute(
            """SELECT id_execucao_previsao, estado,
                      estado_fonte_maritima, estado_fonte_meteorologica,
                      finalizada_em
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


# Busca, para uma praia, o que cada coleta anterior indicava na hora em que terminou.
def carregar_historico(praia: str) -> tuple[list[dict], str, pd.DataFrame]:
    conexao = abrir_conexao_mysql()
    cursor = conexao.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id_ponto, nome_ponto FROM tratado_dimensao_ponto ORDER BY id_ponto")
        praias = cursor.fetchall()
        # Aceita somente praias cadastradas; qualquer outro valor usa a primeira.
        if praia not in [item["id_ponto"] for item in praias]:
            praia = praias[0]["id_ponto"] if praias else ""
        cursor.execute(
            """SELECT e.finalizada_em, p.*, d.orientacao_costa
               FROM bruto_execucao_coleta AS e
               INNER JOIN tratado_previsao_maritima AS p
                  ON p.id_execucao_previsao = e.id_execucao_previsao
                 AND p.previsto_em > e.finalizada_em - INTERVAL 1 HOUR
                 AND p.previsto_em <= e.finalizada_em
               INNER JOIN tratado_dimensao_ponto AS d ON d.id_ponto = p.id_ponto
               WHERE e.estado IN ('sucesso', 'parcial') AND p.id_ponto = %s
               ORDER BY e.finalizada_em DESC LIMIT 50""",
            (praia,),
        )
        return praias, praia, pd.DataFrame(cursor.fetchall())
    finally:
        cursor.close()
        conexao.close()


# Formata números no padrão brasileiro; nulos continuam explícitos.
def formatar_valor(valor: object, unidade: str = "", casas: int = 1) -> str:
    # Mantém campos ausentes explícitos, sem inventar uma medida.
    if pd.isna(valor):
        return "—"
    # O MySQL devolve DECIMAL como Decimal, que também precisa de arredondamento.
    if isinstance(valor, (int, float, Decimal)):
        return escape(f"{valor:.{casas}f}".replace(".", ",") + unidade)
    return escape(str(valor))


# Converte um instante UTC do banco para o horário do Rio de Janeiro.
def horario_local(instante: object) -> str:
    return pd.Timestamp(instante).tz_localize("UTC").tz_convert("America/Sao_Paulo").strftime("%d/%m às %H:%M")


# Calcula as notas e separa somente a previsão da hora atual.
def pontuar(quadro: pd.DataFrame) -> pd.DataFrame:
    orientacoes = dict(zip(quadro["id_ponto"], quadro["orientacao_costa"], strict=False))
    quadro["previsto_em"] = pd.to_datetime(quadro["previsto_em"], utc=True)
    return rankear_praias_por_horario(adicionar_notas_surfe(quadro, orientacoes))


# Monta o cabeçalho comum, com a navegação entre as três áreas.
def cabecalho(ativa: str) -> str:
    links = "".join(
        f"<a class='{'ativa' if nome == ativa else ''}' href='{rota}'>{nome}</a>"
        for nome, rota in (("Hoje", "/"), ("Ranking", "/ranking"), ("Histórico", "/historico"))
    )
    return (
        f"<header class='topo'>{LOGO}<nav class='navegacao'>{links}</nav>"
        "<form method='post' action='/coletar'><button>Atualizar previsões</button></form></header>"
    )


# Monta uma grade de medidas a partir de pares de rótulo e texto já formatado.
def grade(itens: list[tuple[str, str]]) -> str:
    return "<div class='grade'>" + "".join(f"<div>{rotulo}<strong>{valor}</strong></div>" for rotulo, valor in itens) + "</div>"


def grade_meteorologia(linha: object) -> str:
    # Reúne medidas meteorológicas com unidades e indicação de valores ausentes.
    return grade([
        (f"Vento, {formatar_valor(linha.direcao_vento_10m_graus, '°', 0)}", formatar_valor(linha.velocidade_vento_10m_kmh, " km/h")),
        ("Rajadas", formatar_valor(linha.rajadas_vento_10m_kmh, " km/h")),
        ("Temperatura", formatar_valor(linha.temperatura_2m_c, " °C")),
        ("Chuva", formatar_valor(linha.precipitacao_mm, " mm")),
    ])


# Lê a última coleta e devolve as praias na hora atual, ou o motivo de não haver dados.
def carregar_agora() -> tuple[pd.DataFrame, str, str]:
    quadro, execucao = carregar_previsoes()
    # Retorna o estado vazio quando ainda não houve uma coleta utilizável.
    if quadro.empty:
        return quadro, "Ainda não há previsões. Use o botão Atualizar previsões.", ""
    pontuado = pontuar(quadro)
    agora = pontuado[pontuado["previsto_em"] == pd.Timestamp.now(tz="UTC").floor("h")]
    coleta = f"<p>Previsão para agora, da coleta de {horario_local(execucao['finalizada_em'])} (horário de Brasília).</p>"
    # Sinaliza fontes ausentes sem descartar a execução parcial.
    if execucao["estado"] != "sucesso":
        coleta += "<p class='aviso'>Coleta parcial: algumas medidas ou notas podem estar indisponíveis.</p>"
    agora = agora.sort_values("nota_surfe_0_10", ascending=False, na_position="last")
    return agora, "A última coleta não cobre a hora atual. Atualize as previsões.", coleta


def pagina_vazia(ativa: str, motivo: str, aviso: str) -> str:
    return pagina_base(f"{cabecalho(ativa)}<h1>Encontre sua próxima onda</h1><p>{motivo}</p>", aviso)


# Página inicial: melhor praia na hora atual sobre as fotografias locais.
def renderizar_inicio(aviso: str = "") -> str:
    agora, motivo, coleta = carregar_agora()
    # Mostra a mensagem de coleta quando não existe previsão para a hora atual.
    if agora.empty:
        return pagina_vazia("Hoje", motivo, aviso)
    melhor = agora.iloc[0]
    fotos = "".join(f"<div class='fundo-foto {classe}' aria-hidden='true'></div>" for classe in ("foto-onda-verde", "foto-onda-azul", "foto-por-do-sol"))
    corpo = (
        f"{cabecalho('Hoje')}<h1>Encontre sua próxima onda</h1>{coleta}"
        f"<section class='hero'>{fotos}<div><h2 class='grande'>{escape(str(melhor.nome_ponto))}</h2><p>{escape(str(melhor.municipio))}, agora</p>"
        f"<div class='hero-nota'>{formatar_valor(melhor.nota_surfe_0_10)}<small>/10</small></div>"
        f"<a class='botao-claro' href='/ranking?praia={escape(str(melhor.id_ponto), quote=True)}'>Ver no ranking</a></div>"
        f"<div class='hero-onda'>Onda agora<strong>{formatar_valor(melhor.altura_onda_m, ' m', 2)}</strong></div>"
        "<svg class='borda' viewBox='0 0 1200 60' preserveAspectRatio='none' aria-hidden='true'><path d='M0 30C150 0 300 60 450 32S750 0 900 30S1100 55 1200 24V60H0Z'/></svg></section>"
        "<h2 class='secao'>Condições agora</h2>"
        + grade([("Ondulação", formatar_valor(melhor.altura_ondulacao_m, " m", 2)), ("Período", formatar_valor(melhor.periodo_ondulacao_s, " s"))])
        + grade_meteorologia(melhor)
        + "<p class='nota'>Previsão de modelo; as condições reais podem variar.</p>"
    )
    return pagina_base(corpo, aviso)


# Desenha a onda quebrando; a escala vertical acompanha a altura prevista.
def desenhar_onda(altura: object) -> str:
    metros = max(0.0, float(altura)) if pd.notna(altura) else 0.0
    escala = max(0.35, min(1.1, 0.35 + metros * 0.45))
    return (
        f"<div class='onda-animada' style='--escala:{escala:.2f}' role='img' aria-label='Onda quebrando, altura prevista: {formatar_valor(altura, ' m', 2)}'>"
        "<svg viewBox='0 0 1000 300' preserveAspectRatio='xMidYMax slice' aria-hidden='true'>"
        "<path fill='#7CC2E8' d='M0 190C200 170 350 205 520 185S850 170 1000 188V300H0Z'/>"
        "<g class='escala'><g class='onda'>"
        "<path fill='#11689E' d='M-40 262C150 258 300 225 420 150L555 42C640 40 722 82 748 170C752 205 744 232 735 250C820 270 920 258 1040 262V320H-40Z'/>"
        "<path fill='#0A3F66' d='M555 42C500 120 505 205 610 258C690 268 730 262 735 250C650 225 600 170 625 112C650 85 710 105 748 170C722 82 640 40 555 42Z'/>"
        "<path fill='#2C8CC4' d='M250 236C360 205 440 145 555 42C510 125 455 205 340 250Z'/>"
        "<path fill='#F4FBFF' d='M520 70L555 42C640 40 722 82 748 170C712 112 650 72 590 74L566 66L548 82L540 68Z'/></g>"
        "<path class='espuma' fill='#F4FBFF' d='M668 262Q672 222 704 232Q706 190 744 202Q766 168 788 208Q826 198 824 232Q862 232 858 262Z'/></g>"
        "<path fill='#1C7DB8' d='M0 262C180 250 320 278 500 264S820 252 1000 268V300H0Z'/></svg>"
        f"<span><strong>{formatar_valor(altura, ' m', 2)}</strong>altura de onda agora</span></div>"
    )


# Ranking da hora atual, com os detalhes da praia escolhida.
def renderizar_pagina(filtro_praia: str = "", visualizacao: str = "lista", aviso: str = "") -> str:
    agora, motivo, coleta = carregar_agora()
    # Evita montar um ranking com praias ou valores ausentes.
    if agora.empty:
        return pagina_vazia("Ranking", motivo, aviso)
    escolhida = agora[agora["id_ponto"] == filtro_praia]
    praia = escolhida.iloc[0] if not escolhida.empty else agora.iloc[0]
    itens = ""
    for linha in agora.itertuples():
        ativa = " class='ativa'" if linha.id_ponto == praia.id_ponto else ""
        posicao = "—" if pd.isna(linha.posicao_ranking) else f"{int(linha.posicao_ranking)}º"
        itens += (
            f"<li><a{ativa} href='/ranking?praia={escape(str(linha.id_ponto), quote=True)}&visualizacao={visualizacao}'>"
            f"<i>{posicao}</i><span><b>{escape(str(linha.nome_ponto))}</b>{escape(str(linha.municipio))}<br>"
            f"Onda {formatar_valor(linha.altura_onda_m, ' m', 2)}, período {formatar_valor(linha.periodo_ondulacao_s, ' s')}</span>"
            f"<em>{formatar_valor(linha.nota_surfe_0_10)}</em></a></li>"
        )
    base = f"/ranking?praia={escape(str(praia.id_ponto), quote=True)}&visualizacao="
    abas = "".join(
        f"<a class='{'ativa' if modo == visualizacao else ''}' href='{base}{modo}'>{rotulo}</a>"
        for modo, rotulo in (("lista", "Condições"), ("ondas", "Ondas animadas"))
    )
    # Alterna entre a onda ilustrada e as medidas de condição.
    if visualizacao == "ondas":
        painel = desenhar_onda(praia.altura_onda_m)
    else:
        # Mostra o medidor e as medidas quando o modo escolhido é lista.
        nota = 0 if pd.isna(praia.nota_surfe_0_10) else round(float(praia.nota_surfe_0_10) * 10)
        painel = (
            f"<div class='condicoes'><div class='medidor' style='--nota:{nota}'><strong>{formatar_valor(praia.nota_surfe_0_10)}</strong></div>"
            + grade([("Onda", formatar_valor(praia.altura_onda_m, " m", 2)), ("Ondulação", formatar_valor(praia.altura_ondulacao_m, " m", 2)),
                     ("Período", formatar_valor(praia.periodo_ondulacao_s, " s")), ("Direção", formatar_valor(praia.direcao_ondulacao_graus, "°", 0))])
            + "</div>"
        )
    corpo = (
        f"{cabecalho('Ranking')}<h1>Encontre sua próxima onda</h1>{coleta}"
        f"<div class='painel'><section class='cartao'><h2>Ranking das praias</h2><ol class='ranking'>{itens}</ol></section>"
        f"<section class='cartao'><div class='titulo-praia'><div><h2 class='grande'>{escape(str(praia.nome_ponto))}</h2>{escape(str(praia.municipio))}</div>"
        f"<nav class='alternador' aria-label='Visualização'>{abas}</nav></div>{painel}{grade_meteorologia(praia)}"
        "<p class='nota'>Previsão de modelo, não é medição no local.</p></section></div>"
    )
    return pagina_base(corpo, aviso)


# Histórico: registros das coletas anteriores de uma praia.
def renderizar_historico(filtro_praia: str = "") -> str:
    praias, selecionada, quadro = carregar_historico(filtro_praia)
    escolhas = "".join(
        f"<a class='{'ativa' if item['id_ponto'] == selecionada else ''}' href='/historico?praia={escape(str(item['id_ponto']), quote=True)}'>{escape(str(item['nome_ponto']))}</a>"
        for item in praias
    )
    tabela = "<p>Ainda não há coletas para esta praia.</p>"
    # Substitui a mensagem vazia por linhas ordenadas quando há dados históricos.
    if not quadro.empty:
        linhas = "".join(
            f"<tr><td>{horario_local(linha.finalizada_em)}</td><td><b>{formatar_valor(linha.nota_surfe_0_10)}</b></td>"
            f"<td>{formatar_valor(linha.altura_onda_m, ' m', 2)}</td><td>{formatar_valor(linha.periodo_ondulacao_s, ' s')}</td>"
            f"<td>{formatar_valor(linha.velocidade_vento_10m_kmh, ' km/h')}</td></tr>"
            for linha in pontuar(quadro).sort_values("finalizada_em", ascending=False).itertuples()
        )
        tabela = f"<div class='cartao rolagem'><table><thead><tr><th>Coleta</th><th>Nota</th><th>Onda</th><th>Período</th><th>Vento</th></tr></thead><tbody>{linhas}</tbody></table></div>"
    corpo = (
        f"{cabecalho('Histórico')}<h1>Histórico</h1><p>O que cada coleta indicava para a hora em que foi feita (horário de Brasília). "
        "São previsões, não medições, e a nota usa as regras atuais.</p>"
        f"<nav class='alternador praias' aria-label='Praia'>{escolhas}</nav>{tabela}"
    )
    return pagina_base(corpo)


# Estilos da página; fontes e imagens vêm somente da própria aplicação.
CSS = """
@font-face{font-family:Anybody;src:url('/recursos/fonte_anybody.woff2') format('woff2');font-weight:100 900;font-stretch:50% 150%;font-display:swap}
@font-face{font-family:Familjen;src:url('/recursos/fonte_familjen.woff2') format('woff2');font-weight:400 700;font-display:swap}
:root{--azul:#EEF5FB;--fundo:#06111F;--cartao:#0C1D31;--caixa:#122842;--ambar:#EFA81C;--agua:#5BBAF5}
*{box-sizing:border-box}body{margin:0;background:var(--fundo);color:var(--azul);font:14px/1.45 Familjen,system-ui,sans-serif}
main{max-width:1120px;margin:auto;padding:0 18px 42px}
.topo{display:flex;flex-wrap:wrap;gap:14px;align-items:center;justify-content:space-between;padding:20px 0}
h1,.grande,.hero-nota,.hero-onda strong,.medidor strong,em,.onda-animada strong,.grade strong{font-family:Anybody,sans-serif;font-stretch:125%;font-weight:800;font-style:normal}
h1{font-size:clamp(1.6rem,3.8vw,2.5rem);line-height:1.05;margin:15px 0 7px}h2{font-size:1.02rem;margin:0}.grande{font-size:1.7rem}
a{color:inherit;text-decoration:none}a:focus-visible,button:focus-visible{outline:3px solid var(--agua);outline-offset:2px}
.navegacao,.alternador{display:flex;gap:4px;flex-wrap:wrap}
.navegacao a,.alternador a{padding:10px 16px;border-radius:6px;font-weight:700}
.navegacao a.ativa,.alternador a.ativa{background:#173857}
button{font:inherit;font-weight:700;cursor:pointer;border:0;border-radius:6px;min-height:44px;padding:0 20px;background:var(--ambar);color:var(--fundo)}
.cartao{background:var(--cartao);border-radius:10px;padding:15px}
.painel{display:grid;grid-template-columns:minmax(280px,1fr) minmax(0,1.7fr);gap:14px;align-items:start;margin-top:18px}
.ranking{list-style:none;padding:0;margin:12px 0 0;display:grid;gap:8px}
.ranking a{display:flex;gap:12px;align-items:center;padding:12px;border-radius:8px;background:#10243B;border:2px solid transparent}
.ranking a.ativa{background:#173857;border-color:var(--agua)}
.ranking i{font-style:normal;font-weight:700;width:28px;color:var(--agua)}.ranking span{flex:1}.ranking b{display:block}em{font-size:1.3rem;color:var(--agua)}
.titulo-praia{display:flex;flex-wrap:wrap;gap:12px;justify-content:space-between;align-items:center}.alternador{background:var(--fundo);padding:4px;border-radius:8px}
.praias{margin:16px 0;width:fit-content}
.grade{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:10px;margin-top:10px}
.grade div{background:var(--caixa);border-radius:8px;padding:14px}.grade strong{display:block;font-size:1.05rem;margin-top:6px;white-space:nowrap}
.condicoes{display:flex;flex-wrap:wrap;gap:24px;align-items:center;margin:20px 0}.condicoes .grade{flex:1;min-width:250px}
.medidor{width:150px;height:150px;border-radius:50%;display:grid;place-items:center;background:conic-gradient(var(--ambar) calc(var(--nota)*1%),#DCE8F2 0)}
.medidor strong{width:122px;height:122px;border-radius:50%;background:var(--cartao);display:grid;place-items:center;font-size:2.4rem}
.hero{position:relative;isolation:isolate;overflow:hidden;border-radius:12px;min-height:300px;display:flex;flex-wrap:wrap;gap:20px;align-items:center;justify-content:space-between;padding:24px 24px 62px;background:#173857}
.hero:before{content:'';position:absolute;inset:0;z-index:-1;background:rgba(3,11,22,.58)}
.fundo-foto{position:absolute;inset:0;z-index:-2;background-size:cover;background-position:center;opacity:0;animation:24s linear infinite}
.foto-onda-verde{background-image:url('/recursos/onda_tubo_verde.jpeg');animation-name:foto-um}
.foto-onda-azul{background-image:url('/recursos/surfista_onda_azul.jpeg');animation-name:foto-dois}
.foto-por-do-sol{background-image:url('/recursos/onda_por_do_sol.avif');animation-name:foto-tres}
@keyframes foto-um{0%,29%{opacity:1}34%,96%{opacity:0}100%{opacity:1}}
@keyframes foto-dois{0%,30%{opacity:0}35%,62%{opacity:1}68%,100%{opacity:0}}
@keyframes foto-tres{0%,63%{opacity:0}69%,95%{opacity:1}100%{opacity:0}}
.hero-nota{font-size:4.2rem;line-height:1;margin-bottom:12px}.hero-nota small{font-size:1rem}
.botao-claro{display:inline-block;background:var(--azul);color:var(--fundo);border-radius:6px;padding:12px 20px;font-weight:700}
.hero-onda{background:rgba(6,17,31,.85);border-radius:10px;padding:24px 34px;text-align:center}.hero-onda strong{display:block;font-size:2.4rem}
.borda{position:absolute;left:0;bottom:-1px;width:100%;height:48px;fill:var(--fundo)}
.secao{margin-top:28px}
.onda-animada{position:relative;overflow:hidden;height:230px;border-radius:10px;background:#BFE3F7;color:var(--fundo);margin:14px 0}
.onda-animada svg{position:absolute;inset:0;width:100%;height:100%}
.onda-animada span{position:absolute;top:16px;left:18px}.onda-animada strong{display:block;font-size:2.2rem}
.escala{transform:scaleY(var(--escala));transform-origin:0 300px}
.onda{animation:sobe 4.5s ease-in-out infinite alternate}.espuma{animation:bate 2.25s ease-in-out infinite alternate}
@keyframes sobe{from{transform:translate(-14px,7px)}to{transform:translate(8px,0)}}
@keyframes bate{from{transform:translate(0,6px);opacity:.75}to{transform:translate(0,0);opacity:1}}
.rolagem{overflow-x:auto}table{width:100%;border-collapse:collapse;white-space:nowrap}th,td{text-align:left;padding:12px;border-bottom:1px solid #173857}
.aviso{color:#4a3500;background:#fff2d2;border-radius:8px;padding:11px}.nota{color:#A8BED1}
@media(max-width:760px){.painel{grid-template-columns:1fr}.hero{min-height:270px;padding:22px 18px 58px}}
@media(prefers-reduced-motion:reduce){.onda,.espuma,.fundo-foto{animation:none}.foto-onda-verde{opacity:1}}
"""


# Envolve o conteúdo em uma página sem scripts nem recursos remotos.
def pagina_base(conteudo: str, aviso: str = "") -> str:
    mensagem = f"<p class='aviso'>{escape(aviso)}</p>" if aviso else ""
    return (
        "<!doctype html><html lang='pt-BR'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
        f"<title>SurfScore · melhores ondas</title><style>{CSS}{CSS_LOGO}</style><main>{mensagem}{conteudo}</main></html>"
    )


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
        if caminho not in ("/", "/ranking", "/historico"):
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
        if caminho == "/historico":
            self.responder(renderizar_historico(praia))
            return
        self.responder(renderizar_pagina(praia, visualizacao))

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
        self.send_header("Content-Security-Policy", "default-src 'none'; img-src 'self'; font-src 'self'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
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
