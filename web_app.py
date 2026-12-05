"""Interface web local do SpamScan.

Inicie na raiz do projeto com ``python web_app.py`` e abra
http://127.0.0.1:5000 no navegador.
"""

import atexit
from pathlib import Path

from flask import Flask, flash, redirect, render_template, request, url_for

from main import montar_analisador
from src.dominio.mensagem import Canal, Mensagem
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
        self._ligar_observadores()

    def _ligar_observadores(self) -> None:
        """Observer: o Analisador avisa estatísticas e registro a cada veredito."""
        self.analisador.adicionar_observador(self.estatisticas)
        self.analisador.adicionar_observador(self.registro)

    def _desligar_observadores(self) -> None:
        self.analisador.remover_observador(self.estatisticas)
        self.analisador.remover_observador(self.registro)

    def restaurar_analisador(self) -> None:
        """Recria o analisador com todos os filtros e limiares padrão."""
        self._desligar_observadores()
        self.analisador = montar_analisador()
        self._ligar_observadores()

    def fechar(self) -> None:
        """Desliga os observadores e fecha o log ao parar o servidor."""
        self._desligar_observadores()
        if self.registro.aberto:
            self.registro.__exit__(None, None, None)


app = Flask(__name__)
app.config["SECRET_KEY"] = "spam-scan-local-session"
estado = EstadoAplicacao()
atexit.register(estado.fechar)


def _filtrar_mensagens(termo: str, canal_texto: str) -> list[Mensagem]:
    """Aplica a busca por termo (``buscar``) e o filtro de canal (``por_canal``)."""
    mensagens = list(estado.caixa)
    if termo:
        mensagens = estado.caixa.buscar(termo)
    if canal_texto:
        ids_do_canal = {m.id for m in estado.caixa.por_canal(Canal(canal_texto))}
        mensagens = [m for m in mensagens if m.id in ids_do_canal]
    return mensagens


@app.get("/")
def inicio():
    """Mostra mensagens (com busca e filtro por canal), resultados e configuração."""
    termo = request.args.get("q", "").strip()
    canal_texto = request.args.get("canal", "").strip()
    try:
        mensagens = _filtrar_mensagens(termo, canal_texto)
    except ValueError:  # valor de canal que não existe no enum Canal
        flash(f"Canal inválido: {canal_texto!r}.", "error")
        canal_texto = ""
        mensagens = list(estado.caixa)
    except ErroSpamScan as erro:
        flash(f"Busca inválida: {erro}", "error")
        mensagens = list(estado.caixa)

    total = estado.estatisticas.total()
    estatisticas = {
        "total": total,
        "percentual_spam": estado.estatisticas.percentual_spam(),
        "media": estado.estatisticas.media_pontuacao(),
        "por_canal": estado.estatisticas.por_canal(),
    }
    analisador = estado.analisador
    configuracao = {
        "filtros": analisador.filtros,
        "limiar_suspeita": analisador.limiar_suspeita,
        "limiar_spam": analisador.limiar_spam,
        "avaliacoes": analisador.total_avaliacoes,
        "tempo_lote_ms": analisador.tempo_ultimo_lote * 1000,
        "falhas": analisador.erros,
        "mensagens_criadas": Mensagem.total_criadas(),
    }
    return render_template(
        "index.html",
        mensagens=mensagens,
        total_caixa=len(estado.caixa),
        vereditos=estado.vereditos,
        estatisticas=estatisticas,
        configuracao=configuracao,
        canais=list(Canal),
        termo=termo,
        canal_atual=canal_texto,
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
        estado.vereditos.update((veredito.mensagem_id, veredito) for veredito in vereditos)
        flash(
            f"{len(vereditos)} mensagens analisadas em "
            f"{estado.analisador.tempo_ultimo_lote * 1000:.1f} ms.",
            "success",
        )
    except ErroSpamScan as erro:
        flash(f"Não foi possível analisar a caixa: {erro}", "error")
    return redirect(url_for("inicio"))


@app.post("/remover-mensagem/<id_mensagem>")
def remover_mensagem(id_mensagem: str):
    """Remove uma mensagem da caixa (e o veredito dela, se existir)."""
    try:
        removida = estado.caixa.remover(id_mensagem)
        estado.vereditos.pop(removida.id, None)
        flash(f"Mensagem {removida.id} removida da caixa.", "success")
    except ErroSpamScan as erro:
        flash(f"Não foi possível remover a mensagem: {erro}", "error")
    return redirect(url_for("inicio"))


@app.post("/remover-filtro")
def remover_filtro():
    """Tira um filtro do analisador (volta com «Restaurar filtros»)."""
    nome = request.form.get("nome", "")
    try:
        estado.analisador.remover_filtro(nome)
        flash(f"Filtro {nome!r} removido do analisador.", "success")
    except ErroSpamScan as erro:
        flash(f"Não foi possível remover o filtro: {erro}", "error")
    return redirect(url_for("inicio"))


@app.post("/limiares")
def ajustar_limiares():
    """Altera os limiares de suspeita e spam usados nas próximas análises."""
    try:
        suspeita = float(request.form.get("suspeita", "").replace(",", "."))
        spam = float(request.form.get("spam", "").replace(",", "."))
        estado.analisador.configurar_limiares(suspeita, spam)
        flash(f"Limiares atualizados: suspeita a partir de {suspeita:g}, "
              f"spam a partir de {spam:g}.", "success")
    except ValueError:
        flash("Informe números válidos para os dois limiares.", "error")
    except ErroSpamScan as erro:
        flash(f"Limiares inválidos: {erro}", "error")
    return redirect(url_for("inicio"))


@app.post("/restaurar-filtros")
def restaurar_filtros():
    """Volta o analisador ao estado inicial (todos os filtros e limiares padrão)."""
    estado.restaurar_analisador()
    flash("Analisador restaurado: todos os filtros e limiares padrão.", "success")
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
