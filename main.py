"""Ponto de entrada do SpamScan: menu de terminal para analisar mensagens.

Execução, na raiz do repositório::

    python main.py
"""

import unicodedata
from pathlib import Path
from typing import Callable

from src.dominio.caixa import CaixaDeEntrada
from src.dominio.filtro import (
    FiltroExcessoMaiusculas,
    FiltroLinksSuspeitos,
    FiltroPalavrasChave,
    FiltroRemetenteBloqueado,
)
from src.dominio.mensagem import Canal, Mensagem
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
            "7": self._buscar,
            "8": self._listar_por_canal,
            "9": self._remover_mensagem,
            "10": self._remover_filtro,
            "11": self._ajustar_limiares,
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
                self._saida(f"Opção inválida: {opcao!r}. Digite um número de 0 a 11.")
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
            "7) Buscar mensagens por termo\n"
            "8) Listar mensagens de um canal\n"
            "9) Remover uma mensagem da caixa\n"
            "10) Remover um filtro do analisador\n"
            "11) Ajustar limiares de classificação\n"
            "0) Sair"
        )

    # ------------------------------------------------------------------
    # Ações do menu
    # ------------------------------------------------------------------
    def _carregar_exemplos(self) -> None:
        """Carrega a caixa de entrada a partir dos dados de exemplo."""
        self._caixa = self._repositorio.carregar_caixa(ARQUIVO_EXEMPLOS)
        self._vereditos = []
        self._saida(
            f"{len(self._caixa)} mensagens carregadas de {ARQUIVO_EXEMPLOS} "
            f"(objetos Mensagem criados nesta execução: {Mensagem.total_criadas()})."
        )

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
                    f"de {mensagem.remetente} — {mensagem.total_palavras()} palavras")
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
                f"{numero:>3}. {veredito.mensagem_id:<8} {rotulo(veredito.classificacao):<9} "
                f"{float(veredito.total):5.2f}  {self._previa(mensagem)}"
            )
        self._saida(f"\n{len(vereditos)} mensagens analisadas "
                    f"com {THREADS_DO_LOTE} threads "
                    f"em {self._analisador.tempo_ultimo_lote * 1000:.1f} ms.")
        falhas = self._analisador.erros
        if falhas:
            self._saida(f"Atenção: {len(falhas)} falha(s) de filtro registrada(s); "
                        f"a última foi: {falhas[-1]}")

    def _mostrar_estatisticas(self) -> None:
        """Mostra o resumo acumulado pelas estatísticas."""
        self._saida(self._estatisticas.resumo())
        nomes = ", ".join(f.nome for f in self._analisador.filtros) or "nenhum"
        self._saida(f"Filtros ativos: {nomes}")
        self._saida(f"Limiares: suspeita a partir de {self._analisador.limiar_suspeita:g}, "
                    f"spam a partir de {self._analisador.limiar_spam:g}")
        self._saida(f"Avaliações de filtro realizadas: {self._analisador.total_avaliacoes}")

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

    def _buscar(self) -> None:
        """Procura um termo no remetente ou no texto das mensagens da caixa."""
        if not self._caixa_tem_mensagens():
            return
        termo = self._ler("Termo de busca (remetente ou texto): ")
        if termo is None:
            return
        encontradas = self._caixa.buscar(termo)
        if not encontradas:
            self._saida(f"Nenhuma mensagem contém {termo!r}.")
            return
        numeros = {m.id: n for n, m in enumerate(self._caixa, start=1)}
        for mensagem in encontradas:
            self._saida(self._linha_da_mensagem(numeros[mensagem.id], mensagem))
        self._saida(f"{len(encontradas)} mensagem(ns) encontrada(s).")

    def _listar_por_canal(self) -> None:
        """Lista só as mensagens do canal escolhido (email, sms ou comentario)."""
        if not self._caixa_tem_mensagens():
            return
        texto = self._ler("Canal (email, sms ou comentario): ")
        if texto is None:
            return
        canais = {c.name.casefold(): c for c in Canal}
        canal = canais.get(self._sem_acentos(texto).casefold())
        if canal is None:
            self._saida(f"Canal inválido: {texto!r}. Use email, sms ou comentario.")
            return
        numeros = {m.id: n for n, m in enumerate(self._caixa, start=1)}
        mensagens = self._caixa.por_canal(canal)
        for mensagem in mensagens:
            self._saida(self._linha_da_mensagem(numeros[mensagem.id], mensagem))
        self._saida(f"{len(mensagens)} mensagem(ns) do canal {rotulo(canal)}.")

    def _remover_mensagem(self) -> None:
        """Remove da caixa a mensagem escolhida (e o veredito dela, se houver)."""
        if not self._caixa_tem_mensagens():
            return
        mensagem = self._escolher_mensagem()
        if mensagem is None:
            return
        removida = self._caixa.remover(mensagem.id)
        self._vereditos = [v for v in self._vereditos if v.mensagem_id != removida.id]
        self._saida(f"Mensagem {removida.id} removida. Restam {len(self._caixa)} na caixa.")

    def _remover_filtro(self) -> None:
        """Tira um filtro do analisador (volta ao reiniciar o programa)."""
        filtros = self._analisador.filtros
        if not filtros:
            self._saida("O analisador não tem filtros.")
            return
        for numero, filtro in enumerate(filtros, start=1):
            self._saida(f"{numero:>3}. {filtro.nome} (peso {filtro.peso:g})")
        texto = self._ler("Número ou nome do filtro a remover: ")
        if texto is None:
            return
        if texto.isdigit() and 1 <= int(texto) <= len(filtros):
            nome = filtros[int(texto) - 1].nome
        else:
            nome = texto
        self._analisador.remover_filtro(nome)
        restantes = len(self._analisador.filtros)
        self._saida(f"Filtro {nome!r} removido. Restam {restantes} filtro(s).")
        if restantes == 0:
            self._saida("Sem filtros não é possível analisar; reinicie o programa para restaurar.")

    def _ajustar_limiares(self) -> None:
        """Altera os limiares de suspeita e de spam (Enter mantém o valor atual)."""
        atual_suspeita = self._analisador.limiar_suspeita
        atual_spam = self._analisador.limiar_spam
        self._saida(f"Limiares atuais: suspeita >= {atual_suspeita:g}, spam >= {atual_spam:g}")
        suspeita = self._ler_numero("Novo limiar de suspeita: ", atual_suspeita)
        if suspeita is None:
            return
        spam = self._ler_numero("Novo limiar de spam: ", atual_spam)
        if spam is None:
            return
        self._analisador.configurar_limiares(suspeita, spam)
        self._saida(f"Limiares atualizados: suspeita >= {suspeita:g}, spam >= {spam:g}. "
                    "Valem para as próximas análises.")

    # ------------------------------------------------------------------
    # Auxiliares
    # ------------------------------------------------------------------
    def _ler(self, pergunta: str) -> str | None:
        """Lê uma linha; devolve None se a entrada acabou ou veio vazia."""
        try:
            texto = self._entrada(pergunta).strip()
        except EOFError:
            return None
        if not texto:
            self._saida("Nenhum valor informado.")
            return None
        return texto

    def _ler_numero(self, pergunta: str, padrao: float) -> float | None:
        """Lê um número (aceita vírgula); Enter devolve ``padrao``; inválido devolve None."""
        try:
            texto = self._entrada(pergunta).strip()
        except EOFError:
            return None
        if not texto:
            return padrao
        try:
            return float(texto.replace(",", "."))
        except ValueError:
            self._saida(f"Número inválido: {texto!r}.")
            return None

    @staticmethod
    def _sem_acentos(texto: str) -> str:
        """Remove acentos para comparar o que o usuário digitou (comentário = comentario)."""
        decomposto = unicodedata.normalize("NFD", texto)
        return "".join(c for c in decomposto if unicodedata.category(c) != "Mn")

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
            try:
                Menu(analisador, estatisticas, repositorio).executar()
            finally:
                # Desliga os observadores antes de o log fechar no fim do with.
                analisador.remover_observador(registro)
                analisador.remover_observador(estatisticas)
    except ErroSpamScan as erro:
        print(f"Não foi possível iniciar o SpamScan: {erro}")
        return 1
    except KeyboardInterrupt:
        print("\nEncerrado pelo usuário.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
