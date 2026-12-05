"""Ponto de entrada do SpamScan: menu de terminal para analisar mensagens.

Execução, na raiz do repositório::

    python main.py
"""

from pathlib import Path
from typing import Callable

from src.dominio.caixa import CaixaDeEntrada
from src.dominio.filtro import (
    FiltroExcessoMaiusculas,
    FiltroLinksSuspeitos,
    FiltroPalavrasChave,
    FiltroRemetenteBloqueado,
)
from src.dominio.mensagem import Mensagem
from src.dominio.veredito import Veredito
from src.excecoes import ErroSpamScan
from src.persistencia.repositorio import RepositorioJSON
from src.servicos.analisador import Analisador
from src.servicos.estatisticas import Estatisticas, rotulo
from src.servicos.filtro_bayes import FiltroNaiveBayes
from src.servicos.registro import RegistroDeAnalise

RAIZ = Path(__file__).resolve().parent

ARQUIVO_EXEMPLOS = Path("data") / "mensagens_exemplo.json"
ARQUIVO_TREINO = RAIZ / "data" / "treino.csv"
ARQUIVO_CAIXA_SALVA = Path("data") / "caixa_salva.json"
ARQUIVO_VEREDITOS = Path("data") / "vereditos.json"
ARQUIVO_LOG = RAIZ / "data" / "analises.log"

REMETENTES_BLOQUEADOS = {"premio@sorteio-vip.com", "promo@ofertas-hoje.net"}
THREADS_DO_LOTE = 4
TAMANHO_PREVIA = 60
# Os pesos dos filtros somam no máximo 16 pontos; os limites padrão de
# Veredito (30/60) ficavam acima do alcance do analisador e nunca davam spam.
LIMIAR_SUSPEITA = 5.0
LIMIAR_SPAM = 10.0


def montar_analisador() -> Analisador:
    """Cria o Analisador com todos os filtros (regras e Naive Bayes treinado)."""
    bayes = FiltroNaiveBayes()
    bayes.treinar_csv(ARQUIVO_TREINO)

    analisador = Analisador(
        limiar_suspeita=LIMIAR_SUSPEITA,
        limiar_spam=LIMIAR_SPAM,
    )
    for filtro in (
        FiltroPalavrasChave(),
        FiltroLinksSuspeitos(),
        FiltroExcessoMaiusculas(),
        FiltroRemetenteBloqueado(REMETENTES_BLOQUEADOS),
        bayes,
    ):
        analisador.adicionar_filtro(filtro)
    return analisador


class Menu:
    """Menu de terminal que liga caixa, analisador, estatísticas e persistência."""

    def __init__(
        self,
        analisador: Analisador,
        estatisticas: Estatisticas,
        repositorio: RepositorioJSON,
        entrada: Callable[[str], str] = input,
        saida: Callable[[str], None] = print,
    ) -> None:
        """Recebe as dependências; entrada e saída podem ser trocadas em testes."""
        self._analisador = analisador
        self._estatisticas = estatisticas
        self._repositorio = repositorio
        self._entrada = entrada
        self._saida = saida
        self._caixa = CaixaDeEntrada()
        self._vereditos: list[Veredito] = []
        self._acoes: dict[str, Callable[[], None]] = {
            "1": self._carregar_exemplos,
            "2": self._listar_mensagens,
            "3": self._analisar_uma,
            "4": self._analisar_caixa,
            "5": self._mostrar_estatisticas,
            "6": self._salvar,
        }

    # ------------------------------------------------------------------
    # Laço principal
    # ------------------------------------------------------------------
    def executar(self) -> None:
        """Repete o menu até o usuário escolher sair (0) ou encerrar a entrada."""
        self._saida("=== SpamScan — analisador de mensagens ===")
        while True:
            self._exibir_opcoes()
            try:
                opcao = self._entrada("Escolha uma opção: ").strip()
            except EOFError:
                self._saida("\nEntrada encerrada. Até logo!")
                return

            if opcao == "0":
                self._saida("Até logo!")
                return

            acao = self._acoes.get(opcao)
            if acao is None:
                self._saida(f"Opção inválida: {opcao!r}. Digite um número de 0 a 6.")
                continue

            try:
                acao()
            except ErroSpamScan as erro:
                self._saida(f"Erro: {erro}")

    def _exibir_opcoes(self) -> None:
        """Mostra as opções disponíveis."""
        self._saida(
            "\n1) Carregar mensagens de exemplo\n"
            "2) Listar mensagens\n"
            "3) Analisar uma mensagem\n"
            "4) Analisar a caixa inteira\n"
            "5) Mostrar estatísticas\n"
            "6) Salvar caixa e vereditos\n"
            "0) Sair"
        )

    # ------------------------------------------------------------------
    # Ações do menu
    # ------------------------------------------------------------------
    def _carregar_exemplos(self) -> None:
        """Carrega a caixa de entrada a partir dos dados de exemplo."""
        self._caixa = self._repositorio.carregar_caixa(ARQUIVO_EXEMPLOS)
        self._vereditos = []
        self._saida(f"{len(self._caixa)} mensagens carregadas de {ARQUIVO_EXEMPLOS}.")

    def _listar_mensagens(self) -> None:
        """Lista as mensagens da caixa com número, id, canal e prévia."""
        if not self._caixa_tem_mensagens():
            return
        for numero, mensagem in enumerate(self._caixa, start=1):
            self._saida(self._linha_da_mensagem(numero, mensagem))

    def _analisar_uma(self) -> None:
        """Pede uma mensagem (número ou id), analisa e mostra veredito e motivos."""
        if not self._caixa_tem_mensagens():
            return
        mensagem = self._escolher_mensagem()
        if mensagem is None:
            return

        veredito = self._analisador.analisar(mensagem)
        self._vereditos.append(veredito)
        self._saida(f"\nMensagem {mensagem.id} ({rotulo(mensagem.canal())}) "
                    f"de {mensagem.remetente}")
        self._exibir_veredito(veredito)

    def _analisar_caixa(self) -> None:
        """Analisa todas as mensagens em paralelo e resume os resultados."""
        if not self._caixa_tem_mensagens():
            return
        mensagens = list(self._caixa)
        self._estatisticas.limpar()  # as estatísticas passam a refletir esta análise completa
        vereditos = self._analisador.analisar_lote(mensagens, THREADS_DO_LOTE)
        self._vereditos = list(vereditos)

        for numero, (mensagem, veredito) in enumerate(zip(mensagens, vereditos), start=1):
            self._saida(
                f"{numero:>3}. {mensagem.id:<8} {rotulo(veredito.classificacao):<9} "
                f"{float(veredito.total):5.2f}  {self._previa(mensagem)}"
            )
        self._saida(f"\n{len(vereditos)} mensagens analisadas "
                    f"com {THREADS_DO_LOTE} threads.")

    def _mostrar_estatisticas(self) -> None:
        """Mostra o resumo acumulado pelas estatísticas."""
        self._saida(self._estatisticas.resumo())

    def _salvar(self) -> None:
        """Grava a caixa e os vereditos mais recentes em arquivos JSON."""
        if not self._caixa_tem_mensagens():
            return
        self._repositorio.salvar_caixa(self._caixa, ARQUIVO_CAIXA_SALVA)
        self._saida(f"Caixa salva em {ARQUIVO_CAIXA_SALVA}.")
        if self._vereditos:
            self._repositorio.salvar_vereditos(self._vereditos, ARQUIVO_VEREDITOS)
            self._saida(f"{len(self._vereditos)} vereditos salvos em {ARQUIVO_VEREDITOS}.")
        else:
            self._saida("Nenhum veredito para salvar ainda (analise uma mensagem antes).")

    # ------------------------------------------------------------------
    # Auxiliares
    # ------------------------------------------------------------------
    def _caixa_tem_mensagens(self) -> bool:
        """Avisa o usuário quando a caixa está vazia."""
        if len(self._caixa) == 0:
            self._saida("A caixa está vazia. Use a opção 1 para carregar os exemplos.")
            return False
        return True

    def _escolher_mensagem(self) -> Mensagem | None:
        """Lê o número ou o id da mensagem; devolve None se a entrada for inválida."""
        self._listar_mensagens()
        try:
            texto = self._entrada("Número ou id da mensagem: ").strip()
        except EOFError:
            return None
        if not texto:
            self._saida("Nenhuma mensagem escolhida.")
            return None

        mensagens = list(self._caixa)
        if texto.isdigit():
            numero = int(texto)
            if 1 <= numero <= len(mensagens):
                return mensagens[numero - 1]
        else:
            for mensagem in mensagens:
                if str(mensagem.id) == texto:
                    return mensagem

        self._saida(f"Mensagem não encontrada: {texto!r}.")
        return None

    def _exibir_veredito(self, veredito: Veredito) -> None:
        """Mostra classificação, pontuação total e motivos."""
        self._saida(f"Classificação: {rotulo(veredito.classificacao)}")
        self._saida(f"Pontuação total: {float(veredito.total):.1f}")
        motivos = veredito.motivos()
        if isinstance(motivos, str):
            motivos = [motivos]
        self._saida("Motivos:")
        if not motivos:
            self._saida("- nenhum filtro encontrou sinais de risco")
        for motivo in motivos:
            self._saida(f"- {motivo}")

    def _linha_da_mensagem(self, numero: int, mensagem: Mensagem) -> str:
        """Formata uma linha da listagem de mensagens."""
        return (
            f"{numero:>3}. {mensagem.id:<8} {rotulo(mensagem.canal()):<10} "
            f"{mensagem.remetente[:28]:<28} {self._previa(mensagem)}"
        )

    @staticmethod
    def _previa(mensagem: Mensagem) -> str:
        """Primeiros caracteres do texto analisado, em uma linha."""
        texto = " ".join(mensagem.texto_analisavel().split())
        if len(texto) > TAMANHO_PREVIA:
            return texto[: TAMANHO_PREVIA - 3] + "..."
        return texto


def main() -> int:
    """Monta o sistema, abre o registro em um bloco with e executa o menu."""
    estatisticas = Estatisticas()
    repositorio = RepositorioJSON(RAIZ)

    try:
        analisador = montar_analisador()
        with RegistroDeAnalise(ARQUIVO_LOG) as registro:
            # Observer: o Analisador avisa estatísticas e registro a cada veredito.
            analisador.adicionar_observador(estatisticas)
            analisador.adicionar_observador(registro)
            Menu(analisador, estatisticas, repositorio).executar()
    except ErroSpamScan as erro:
        print(f"Não foi possível iniciar o SpamScan: {erro}")
        return 1
    except KeyboardInterrupt:
        print("\nEncerrado pelo usuário.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
