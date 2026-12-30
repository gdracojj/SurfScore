# Este módulo apresenta previsões e rankings do WaveView em uma interface local.

from datetime import datetime, timedelta, timezone
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import pandas as pd

from codigo.analise.calculadora_surf_score import adicionar_notas_surfe
from codigo.analise.rankeador_praias import rankear_praias_por_horario
from codigo.coleta.executar_pipeline import executar_pipeline
from codigo.utilitarios.conexao_mysql import abrir_conexao_mysql

# Define a porta interna do contêiner; Docker publica somente em loopback no host.
PORTA = 8765


# Carrega as previsões da rodada concluída mais recente e seus pontos cadastrados.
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
            """SELECT p.id_ponto, d.nome_ponto, d.orientacao_costa,
                      p.id_execucao_previsao,
                      p.previsto_em, p.altura_onda_m, p.direcao_onda_graus,
                      p.periodo_onda_s, p.altura_ondulacao_m,
                      p.direcao_ondulacao_graus, p.periodo_ondulacao_s,
                      p.velocidade_vento_10m_kmh, p.direcao_vento_10m_graus
               FROM tratado_previsao_maritima AS p
               INNER JOIN tratado_dimensao_ponto AS d ON d.id_ponto = p.id_ponto
               WHERE p.id_execucao_previsao = %s
               ORDER BY p.previsto_em, p.id_ponto""",
            (execucao["id_execucao_previsao"],),
        )
        linhas = cursor.fetchall()
        # Converte resultados nomeados em um quadro tabular para cálculo aprovado.
        return pd.DataFrame(linhas), execucao
    finally:
        # Fecha cursor e conexão também quando a leitura falha.
        cursor.close()
        conexao.close()


# Escapa valores exibidos e formata nulos de forma explícita.
def formatar_valor(valor: object, unidade: str = "") -> str:
    # Apresenta campos ausentes sem inventar uma medida.
    if pd.isna(valor):
        return "—"
    # Formata números com uma casa decimal e protege texto contra HTML.
    if isinstance(valor, (int, float)):
        return escape(f"{valor:.1f}{unidade}")
    return escape(str(valor))


# Renderiza o painel com ranking por horário e uma tabela de previsões próximas.
def renderizar_pagina(filtro_praia: str = "", horizonte: int = 24, aviso: str = "") -> str:
    # Obtém a rodada salva e mostra orientação de primeiro uso quando ainda vazia.
    quadro, execucao = carregar_previsoes()
    if quadro.empty:
        # Mantém o app acessível antes da primeira coleta e aponta o comando de atualização.
        conteudo = "<section class='vazio'><h2>Ainda não há previsões</h2><p>Use o botão abaixo para coletar previsões públicas das APIs.</p></section><form method='post' action='/coletar'><button>Coletar previsões agora</button></form>"
        return pagina_base(conteudo, aviso)

    # Calcula nota e posições com os parâmetros aprovados por praia.
    orientacoes = dict(zip(quadro["id_ponto"], quadro["orientacao_costa"], strict=False))
    quadro["previsto_em"] = pd.to_datetime(quadro["previsto_em"], utc=True)
    pontuado = rankear_praias_por_horario(adicionar_notas_surfe(quadro, orientacoes))
    agora = pd.Timestamp.now(tz="UTC")
    limite = agora + timedelta(hours=horizonte)
    janela = pontuado[(pontuado["previsto_em"] >= agora) & (pontuado["previsto_em"] <= limite)].copy()
    # Aplica filtro de praia apenas depois de calcular o ranking de todas as praias.
    if filtro_praia:
        janela = janela[janela["id_ponto"] == filtro_praia]

    # Constrói opções a partir do cadastro retornado pelo próprio banco.
    opcoes = "<option value=''>Todas as praias</option>"
    for identificador, nome in quadro[["id_ponto", "nome_ponto"]].drop_duplicates().itertuples(index=False, name=None):
        selecionado = " selected" if identificador == filtro_praia else ""
        opcoes += f"<option value='{escape(str(identificador), quote=True)}'{selecionado}>{escape(str(nome))}</option>"

    # Apresenta um resumo do horário mais próximo com ranking calculado.
    ranking_html = "<p>Sem horários disponíveis no horizonte escolhido.</p>"
    if not janela.empty:
        horario_destaque = janela["previsto_em"].min()
        ranking = janela[janela["previsto_em"] == horario_destaque].sort_values("nota_surfe_0_10", ascending=False, na_position="last")
        itens = "".join(
            f"<li><span>{escape(str(linha.nome_ponto))}</span><strong>{formatar_valor(linha.nota_surfe_0_10, '/10')}</strong><small>posição {formatar_valor(linha.posicao_ranking)} · onda {formatar_valor(linha.altura_onda_m, ' m')} · ondulação {formatar_valor(linha.altura_ondulacao_m, ' m')} · período {formatar_valor(linha.periodo_ondulacao_s, ' s')}</small></li>"
            for linha in ranking.itertuples()
        )
        ranking_html = f"<p class='sub'>Horário: {horario_destaque.strftime('%d/%m %H:%M')} UTC</p><ol class='ranking'>{itens}</ol>"

    # Prepara tabela horária escapando nomes e formatando medidas ausentes.
    linhas_html = "".join(
        f"<tr><td>{linha.previsto_em.strftime('%d/%m %H:%M')} UTC</td><td>{escape(str(linha.nome_ponto))}</td><td>{formatar_valor(linha.nota_surfe_0_10, '/10')}</td><td>{formatar_valor(linha.altura_onda_m, ' m')}</td><td>{formatar_valor(linha.altura_ondulacao_m, ' m')}</td><td>{formatar_valor(linha.periodo_ondulacao_s, ' s')}</td><td>{formatar_valor(linha.velocidade_vento_10m_kmh, ' km/h')}</td></tr>"
        for linha in janela.sort_values(["previsto_em", "posicao_ranking"], na_position="last").itertuples()
    )
    tabela = f"<div class='rolagem'><table><thead><tr><th>Horário</th><th>Praia</th><th>Nota</th><th>Onda</th><th>Ondulação</th><th>Período</th><th>Vento</th></tr></thead><tbody>{linhas_html}</tbody></table></div>"
    # Exibe execução e controles locais sem incluir bibliotecas ou fontes externas.
    # Expõe o estado de cada fonte e explica notas ausentes em execução parcial.
    estado_execucao = escape(str(execucao["estado"]))
    estado_maritimo = escape(str(execucao["estado_fonte_maritima"]))
    estado_meteorologico = escape(str(execucao["estado_fonte_meteorologica"] or "não executada"))
    aviso_parcial = ""
    if execucao["estado"] != "sucesso":
        # Explica que dados e notas dependentes de uma fonte ausente podem faltar.
        aviso_parcial = "<p class='aviso'>Coleta parcial: uma ou mais fontes não concluíram. Medidas e notas que dependem desses dados aparecem como indisponíveis.</p>"
    opcoes_horizonte = ""
    for valor_horizonte in (6, 12, 24, 48):
        # Marca o horizonte atual sem aceitar valores fora da lista do painel.
        selecionado = " selected" if valor_horizonte == horizonte else ""
        opcoes_horizonte += f"<option value='{valor_horizonte}'{selecionado}>{valor_horizonte} horas</option>"
    corpo = f"{aviso_parcial}<section class='cabecalho'><div><p class='etiqueta'>WaveView · previsão</p><h1>Condições para surfe</h1><p class='sub'>Execução <code>{escape(str(execucao['id_execucao_previsao']))}</code> · estado {estado_execucao} · Marinha: {estado_maritimo} · Meteorologia: {estado_meteorologico} · horários UTC</p><form method='post' action='/coletar'><button>Coletar previsões agora</button></form></div><form method='get'><label>Praia<select name='praia'>{opcoes}</select></label><label>Horizonte<select name='horas'>{opcoes_horizonte}</select></label><button>Atualizar vista</button></form></section><section class='cartao'><h2>Ranking no próximo horário disponível</h2>{ranking_html}</section><section class='cartao'><h2>Previsões nas próximas {horizonte} horas</h2>{tabela}</section><p class='nota'>Nota de 0 a 10 baseada em onda, ondulação e vento. Previsões de modelo podem divergir das condições locais.</p>"
    return pagina_base(corpo, aviso)


# Envolve o conteúdo em uma página sem scripts, fontes ou recursos remotos.
def pagina_base(conteudo: str, aviso: str = "") -> str:
    # Escapa avisos de processamento antes de interpolar em HTML.
    mensagem = f"<p class='aviso'>{escape(aviso)}</p>" if aviso else ""
    return f"""<!doctype html><html lang='pt-BR'><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'><title>WaveView · condições para surfe</title><style>
    :root{{color-scheme:light;--azul:#123d55;--agua:#dff5f2;--fundo:#f4f7f6;--texto:#17313d}}*{{box-sizing:border-box}}body{{margin:0;background:var(--fundo);color:var(--texto);font:16px/1.5 system-ui,sans-serif}}main{{max-width:1120px;margin:auto;padding:32px 20px 60px}}.cabecalho{{display:flex;justify-content:space-between;gap:24px;align-items:end;margin:12px 0 26px}}h1{{font-size:clamp(2rem,5vw,3.5rem);line-height:1.05;margin:4px 0 12px}}h2{{margin-top:0;font-size:1.2rem}}.etiqueta{{text-transform:uppercase;letter-spacing:.12em;color:#287e83;font-weight:700;font-size:.78rem}}.sub,.nota{{color:#637983;font-size:.9rem}}.cabecalho form{{display:flex;align-items:end;gap:10px;flex-wrap:wrap}}label{{font-size:.8rem;font-weight:650;display:grid;gap:4px}}select,button{{font:inherit;border:1px solid #b8c9cc;border-radius:8px;padding:9px 11px;background:white;color:var(--texto)}}button{{background:var(--azul);color:white;border-color:var(--azul);font-weight:700;cursor:pointer}}.cartao,.vazio{{background:white;border:1px solid #e1e9e8;border-radius:16px;padding:22px;margin:16px 0;box-shadow:0 8px 25px #17313d0a}}.ranking{{list-style:none;padding:0;margin:10px 0 0;display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px}}.ranking li{{background:var(--agua);padding:13px;border-radius:10px;display:grid;grid-template-columns:1fr auto;gap:3px 10px}}.ranking strong{{color:#12696a;font-size:1.15rem}}.ranking small{{grid-column:1/-1;color:#506b72}}.rolagem{{overflow:auto}}table{{border-collapse:collapse;width:100%;white-space:nowrap}}th,td{{padding:11px 12px;border-bottom:1px solid #e6eded;text-align:left}}th{{font-size:.78rem;text-transform:uppercase;letter-spacing:.04em;color:#577077}}.aviso{{background:#fff4d9;padding:12px;border-radius:8px}}code{{overflow-wrap:anywhere}}@media(max-width:680px){{.cabecalho{{align-items:start;flex-direction:column}}main{{padding-top:20px}}}}
    </style><main>{mensagem}{conteudo}</main></html>"""


# Atende somente a interface HTTP local e protege cabeçalhos e métodos aceitos.
class ManipuladorLocal(BaseHTTPRequestHandler):
    # Restringe leituras ao painel e à rota local de atualização.
    def do_GET(self) -> None:
        # Rejeita caminhos desconhecidos sem revelar arquivos do servidor.
        if urlsplit(self.path).path != "/":
            self.send_error(404)
            return
        parametros = parse_qs(urlsplit(self.path).query)
        # Limita filtros a valores conhecidos, evitando consulta arbitrária.
        praia = parametros.get("praia", [""])[0]
        try:
            # Aceita somente os horizontes exibidos pela própria interface.
            horas_solicitadas = int(parametros.get("horas", ["24"])[0])
            if horas_solicitadas not in (6, 12, 24, 48):
                horas_solicitadas = 24
        except ValueError:
            # Usa o horizonte padrão quando a entrada não é numérica.
            horas_solicitadas = 24
        self.responder(renderizar_pagina(praia, horas_solicitadas))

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
            pagina = renderizar_pagina(aviso=mensagem)
        except Exception:
            # Mantém detalhes internos nos logs do contêiner e informa falha genérica.
            self.log_error("Falha ao atualizar previsões")
            pagina = renderizar_pagina(aviso="A coleta falhou. O painel mantém a última execução com dados disponíveis; consulte os registros do contêiner.")
        self.responder(pagina)

    # Envia HTML com cabeçalhos que restringem conteúdo e incorporação.
    def responder(self, conteudo: str) -> None:
        # Codifica saída textual e define cabeçalhos de segurança do painel local.
        corpo = conteudo.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(corpo)))
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(corpo)


# Inicia servidor em rede interna do contêiner; Compose limita publicação ao host local.
def main() -> None:
    # Cria servidor concorrente para que consultas não bloqueiem atualizações simultâneas.
    servidor = ThreadingHTTPServer(("0.0.0.0", PORTA), ManipuladorLocal)
    print(f"WaveView disponível na porta local {PORTA}", flush=True)
    servidor.serve_forever()


# Executa servidor somente quando este módulo é iniciado como aplicação.
if __name__ == "__main__":
    # Mantém o servidor ativo até seu encerramento pelo operador.
    main()
