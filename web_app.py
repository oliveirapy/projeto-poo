"""Interface web local do SpamScan.

Inicie na raiz do projeto com ``python web_app.py`` e abra
http://127.0.0.1:5000 no navegador.
"""

import atexit
from pathlib import Path

from flask import Flask, flash, redirect, render_template, url_for

from main import montar_analisador
from src.dominio.caixa import CaixaDeEntrada
from src.excecoes import ErroSpamScan
from src.persistencia.repositorio import RepositorioJSON
from src.servicos.estatisticas import Estatisticas
from src.servicos.registro import RegistroDeAnalise


RAIZ = Path(__file__).resolve().parent
ARQUIVO_EXEMPLOS = Path("data") / "mensagens_exemplo.json"
ARQUIVO_CAIXA = Path("data") / "caixa_salva.json"
ARQUIVO_VEREDITOS = Path("data") / "vereditos.json"
ARQUIVO_LOG = RAIZ / "data" / "analises.log"

ROTULOS_CLASSIFICACAO = {
    "LEGITIMA": "Legítima",
    "SUSPEITA": "Suspeita",
    "SPAM": "Spam",
}


class EstadoAplicacao:
    """Serviços e dados compartilhados durante a execução do servidor local."""

    def __init__(self) -> None:
        self.repositorio = RepositorioJSON(RAIZ)
        self.analisador = montar_analisador()
        self.estatisticas = Estatisticas()
        self.caixa = self.repositorio.carregar_caixa(ARQUIVO_EXEMPLOS)
        self.vereditos = {}

        # O registro fica aberto durante a vida do servidor e fecha ao encerrar.
        self.registro = RegistroDeAnalise(ARQUIVO_LOG)
        self.registro.__enter__()
        self.analisador.adicionar_observador(self.estatisticas)
        self.analisador.adicionar_observador(self.registro)

    def fechar(self) -> None:
        """Fecha o log ao parar o servidor."""
        if self.registro.aberto:
            self.registro.__exit__(None, None, None)


app = Flask(__name__)
app.config["SECRET_KEY"] = "spam-scan-local-session"
estado = EstadoAplicacao()
atexit.register(estado.fechar)


@app.get("/")
def inicio():
    """Mostra mensagens, resultados recentes e estatísticas."""
    total = estado.estatisticas.total()
    estatisticas = {
        "total": total,
        "percentual_spam": estado.estatisticas.percentual_spam(),
        "media": estado.estatisticas.media_pontuacao(),
        "por_canal": estado.estatisticas.por_canal(),
    }
    return render_template(
        "index.html",
        mensagens=list(estado.caixa),
        vereditos=estado.vereditos,
        estatisticas=estatisticas,
        rotulos=ROTULOS_CLASSIFICACAO,
    )


@app.post("/carregar-exemplos")
def carregar_exemplos():
    """Recarrega as mensagens de demonstração do arquivo JSON."""
    try:
        estado.caixa = estado.repositorio.carregar_caixa(ARQUIVO_EXEMPLOS)
        estado.vereditos.clear()
        estado.estatisticas.limpar()
        flash(f"{len(estado.caixa)} mensagens de exemplo carregadas.", "success")
    except ErroSpamScan as erro:
        flash(f"Não foi possível carregar os exemplos: {erro}", "error")
    return redirect(url_for("inicio"))


@app.post("/analisar/<id_mensagem>")
def analisar_uma(id_mensagem: str):
    """Analisa uma mensagem identificada pelo seu id."""
    try:
        mensagem = estado.caixa.obter(id_mensagem)
        veredito = estado.analisador.analisar(mensagem)
        estado.vereditos[mensagem.id] = veredito
        flash(f"Análise concluída para a mensagem {mensagem.id}.", "success")
    except ErroSpamScan as erro:
        flash(f"Não foi possível analisar a mensagem: {erro}", "error")
    return redirect(url_for("inicio"))


@app.post("/analisar-todas")
def analisar_todas():
    """Analisa a caixa em paralelo e conserva cada resultado associado ao id."""
    mensagens = list(estado.caixa)
    if not mensagens:
        flash("A caixa está vazia.", "error")
        return redirect(url_for("inicio"))
    try:
        estado.estatisticas.limpar()  # evita contar duas vezes mensagens já analisadas
        vereditos = estado.analisador.analisar_lote(mensagens, n_threads=4)
        estado.vereditos.update(
            (mensagem.id, veredito)
            for mensagem, veredito in zip(mensagens, vereditos)
        )
        flash(f"{len(vereditos)} mensagens analisadas.", "success")
    except ErroSpamScan as erro:
        flash(f"Não foi possível analisar a caixa: {erro}", "error")
    return redirect(url_for("inicio"))


@app.post("/salvar")
def salvar():
    """Salva a caixa atual e os vereditos já calculados em JSON."""
    try:
        estado.repositorio.salvar_caixa(estado.caixa, ARQUIVO_CAIXA)
        if estado.vereditos:
            estado.repositorio.salvar_vereditos(
                estado.vereditos.values(), ARQUIVO_VEREDITOS
            )
        flash("Caixa e resultados salvos na pasta data/.", "success")
    except ErroSpamScan as erro:
        flash(f"Não foi possível salvar os dados: {erro}", "error")
    return redirect(url_for("inicio"))


if __name__ == "__main__":
    # Loopback mantém o servidor acessível somente neste computador.
    app.run(host="127.0.0.1", port=5000, debug=False, threaded=True)
