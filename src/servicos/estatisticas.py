"""Estatísticas acumuladas das análises feitas pelo SpamScan."""

from collections import Counter
from enum import Enum
import threading
from typing import Any, TYPE_CHECKING

from src.dominio.observador import Observador
from src.excecoes import ErroValidacao

if TYPE_CHECKING:
    from src.dominio.mensagem import Mensagem
    from src.dominio.veredito import Veredito


def rotulo(valor: Any) -> str:
    """Converte um enum (ou qualquer valor) em um texto estável para contagem."""
    if isinstance(valor, Enum):
        return valor.name
    return str(valor)


class Estatisticas(Observador):
    """Acumula contagens e médias dos vereditos recebidos.

    Como o Analisador pode avisar de várias threads ao mesmo tempo, todas as
    alterações do estado interno acontecem sob um Lock; assim nenhuma
    contagem se perde por condição de corrida.
    """

    def __init__(self) -> None:
        """Cria as estatísticas zeradas."""
        self._lock = threading.Lock()
        self._total = 0
        self._soma_pontuacao = 0.0
        self._por_classificacao: Counter[str] = Counter()
        self._por_canal: Counter[str] = Counter()
        self._acionamentos: Counter[str] = Counter()

    def registrar(self, veredito: "Veredito", canal: Any) -> None:
        """Soma um veredito às estatísticas.

        Um filtro conta como "acionado" quando sua pontuação foi maior que zero.
        """
        if veredito is None or canal is None:
            raise ErroValidacao("Veredito e canal são obrigatórios para registrar.")

        # A leitura do veredito não altera estado compartilhado; fica fora do Lock.
        try:
            classificacao = rotulo(veredito.classificacao)
            pontos = float(veredito.total)
            acionados = [p.filtro for p in veredito.pontuacoes if p.valor > 0]
        except (AttributeError, TypeError, ValueError) as erro:
            raise ErroValidacao("O veredito recebido está incompleto.") from erro

        with self._lock:
            self._total += 1
            self._soma_pontuacao += pontos
            self._por_classificacao[classificacao] += 1
            self._por_canal[rotulo(canal)] += 1
            self._acionamentos.update(acionados)

    def limpar(self) -> None:
        """Zera todos os contadores (antes de reanalisar a caixa inteira)."""
        with self._lock:
            self._total = 0
            self._soma_pontuacao = 0.0
            self._por_classificacao.clear()
            self._por_canal.clear()
            self._acionamentos.clear()

    def atualizar(self, veredito: "Veredito", mensagem: "Mensagem") -> None:
        """Implementa Observador: registra o veredito com o canal da mensagem."""
        self.registrar(veredito, mensagem.canal())

    def total(self) -> int:
        """Quantidade de análises registradas."""
        with self._lock:
            return self._total

    def percentual_spam(self) -> float:
        """Percentual (0 a 100) de análises classificadas como SPAM."""
        with self._lock:
            if self._total == 0:
                return 0.0
            return 100.0 * self._por_classificacao["SPAM"] / self._total

    def por_canal(self) -> dict[str, int]:
        """Quantidade de análises por canal (cópia, segura para o chamador)."""
        with self._lock:
            return dict(self._por_canal)

    def por_classificacao(self) -> dict[str, int]:
        """Quantidade de análises por classificação."""
        with self._lock:
            return dict(self._por_classificacao)

    def filtros_mais_acionados(self, n: int = 3) -> list[tuple[str, int]]:
        """Os n filtros que mais pontuaram, do mais para o menos acionado."""
        if isinstance(n, bool) or not isinstance(n, int) or n <= 0:
            raise ErroValidacao("n precisa ser um inteiro maior que zero.")
        with self._lock:
            ordenados = sorted(
                self._acionamentos.items(), key=lambda item: (-item[1], item[0])
            )
        return ordenados[:n]

    def media_pontuacao(self) -> float:
        """Pontuação total média dos vereditos registrados."""
        with self._lock:
            if self._total == 0:
                return 0.0
            return self._soma_pontuacao / self._total

    def resumo(self) -> str:
        """Texto com as estatísticas, pronto para exibir ao usuário."""
        total = self.total()
        if total == 0:
            return "Nenhuma mensagem foi analisada ainda."

        linhas = [
            f"Mensagens analisadas: {total}",
            f"Spam: {self.percentual_spam():.1f}%",
            f"Pontuação média: {self.media_pontuacao():.2f}",
            "Por classificação: " + _formatar(self.por_classificacao()),
            "Por canal: " + _formatar(self.por_canal()),
        ]
        mais_acionados = self.filtros_mais_acionados(3)
        if mais_acionados:
            lista = ", ".join(f"{nome} ({vezes}x)" for nome, vezes in mais_acionados)
            linhas.append("Filtros mais acionados: " + lista)
        else:
            linhas.append("Filtros mais acionados: nenhum filtro pontuou ainda.")
        return "\n".join(linhas)

    def __repr__(self) -> str:
        """Representação curta, útil em depuração."""
        return f"Estatisticas(total={self.total()})"


def _formatar(contagens: dict[str, int]) -> str:
    """Formata um dicionário de contagens como 'A=1, B=2'."""
    return ", ".join(f"{chave}={valor}" for chave, valor in sorted(contagens.items()))
