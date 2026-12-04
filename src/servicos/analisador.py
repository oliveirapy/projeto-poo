"""``Analisador``: aplica um conjunto de filtros às mensagens e emite os vereditos."""
from __future__ import annotations

import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Iterable

from src.dominio.filtro import Filtro
from src.dominio.mensagem import Mensagem
from src.dominio.observador import Observador
from src.dominio.pontuacao import Pontuacao
from src.dominio.veredito import Veredito
from src.excecoes import ErroFiltro, ErroValidacao
from src.servicos.cronometro import Cronometro
from src.utilitarios import exigir_inteiro

_log = logging.getLogger(__name__)


class Analisador:
    """Aplica filtros a mensagens e devolve um ``Veredito`` por mensagem.

    Agregação com ``Filtro``: os filtros existem independentemente do analisador
    (são recebidos prontos e podem ser adicionados/removidos a qualquer momento).
    O analisador os trata de forma polimórfica, chamando ``filtro.avaliar``.

    Se um filtro lançar ``ErroFiltro``, a falha é registrada em ``erros`` e a
    análise continua com os demais filtros.
    """

    def __init__(
        self,
        filtros: Iterable[Filtro] = (),
        limiar_suspeita: float = Veredito.LIMIAR_SUSPEITA_PADRAO,
        limiar_spam: float = Veredito.LIMIAR_SPAM_PADRAO,
    ) -> None:
        self._limiar_suspeita, self._limiar_spam = Veredito.validar_limiares(limiar_suspeita, limiar_spam)
        self._filtros: list[Filtro] = []
        for filtro in filtros:
            self.adicionar_filtro(filtro)
        self._trava = threading.Lock()      # protege _erros e _avaliacoes (estado compartilhado entre threads)
        self._erros: list[str] = []
        self._avaliacoes = 0
        self._tempo_ultimo_lote = 0.0
        self._observadores: list[Observador] = []

    # Configuração ------------------------------------------------------------------
    @property
    def filtros(self) -> tuple[Filtro, ...]:
        """Filtros configurados (tupla imutável)."""
        return tuple(self._filtros)

    @property
    def limiar_suspeita(self) -> float:
        return self._limiar_suspeita

    @property
    def limiar_spam(self) -> float:
        return self._limiar_spam

    def configurar_limiares(self, suspeita: float, spam: float) -> None:
        """Altera os limiares (validando ``0 < suspeita < spam <= 100``)."""
        self._limiar_suspeita, self._limiar_spam = Veredito.validar_limiares(suspeita, spam)

    def adicionar_filtro(self, filtro: Filtro) -> None:
        """Adiciona um filtro; recusa objetos que não são ``Filtro`` e nomes repetidos."""
        if not isinstance(filtro, Filtro):
            raise ErroFiltro(f"esperado Filtro, recebido {type(filtro).__name__}")
        if any(f.nome == filtro.nome for f in self._filtros):
            raise ErroFiltro(f"já existe um filtro chamado {filtro.nome!r}")
        self._filtros.append(filtro)

    def remover_filtro(self, nome: str) -> None:
        """Remove o filtro com o nome dado (``ErroFiltro`` se não existir)."""
        for filtro in self._filtros:
            if filtro.nome == nome:
                self._filtros.remove(filtro)
                return
        raise ErroFiltro(f"filtro {nome!r} não encontrado")

    def adicionar_observador(self, observador: Observador) -> None:
        """Registra um observador que receberá cada veredito calculado."""
        if not isinstance(observador, Observador):
            raise ErroValidacao(
                f"esperado Observador, recebido {type(observador).__name__}"
            )
        with self._trava:
            if observador not in self._observadores:
                self._observadores.append(observador)

    def remover_observador(self, observador: Observador) -> None:
        """Remove um observador registrado; não faz nada se ele não estiver na lista."""
        with self._trava:
            if observador in self._observadores:
                self._observadores.remove(observador)

    def _notificar_observadores(self, veredito: Veredito, mensagem: Mensagem) -> None:
        """Notifica uma cópia da lista para não manter o Lock durante callbacks."""
        with self._trava:
            observadores = tuple(self._observadores)
        for observador in observadores:
            observador.atualizar(veredito, mensagem)

    # Falhas e métricas ----------------------------------------------------------------
    @property
    def erros(self) -> tuple[str, ...]:
        """Falhas de filtros registradas até agora (cópia imutável)."""
        with self._trava:
            return tuple(self._erros)

    @property
    def total_avaliacoes(self) -> int:
        """Quantas avaliações de filtro já foram tentadas (com ou sem sucesso)."""
        with self._trava:
            return self._avaliacoes

    @property
    def tempo_ultimo_lote(self) -> float:
        """Duração, em segundos, do último ``analisar_lote``."""
        return self._tempo_ultimo_lote

    def _registrar_erro(self, filtro: Filtro, mensagem: Mensagem, erro: ErroFiltro) -> None:
        texto = f"[{filtro.nome}] mensagem #{mensagem.id}: {erro}"
        if erro.__cause__ is not None:
            texto += f" (causa: {erro.__cause__!r})"
        with self._trava:
            self._erros.append(texto)
        _log.warning("falha de filtro: %s", texto)

    def _contar_avaliacao(self) -> None:
        with self._trava:
            self._avaliacoes += 1

    # Análise -----------------------------------------------------------------------
    def analisar(self, mensagem: Mensagem) -> Veredito:
        """Avalia a mensagem com cada filtro e soma as pontuações num ``Veredito``.

        Um filtro que lança ``ErroFiltro`` é registrado e vale 0 ponto nesta análise.
        Se *todos* os filtros falharem não há base para um veredito, e o erro é
        relançado com ``raise ... from`` apontando a última falha.
        """
        if not isinstance(mensagem, Mensagem):
            raise ErroValidacao(f"esperada Mensagem, recebido {type(mensagem).__name__}")
        filtros = self.filtros                  # instantâneo: seguro mesmo se alguém alterar a lista
        if not filtros:
            raise ErroFiltro("nenhum filtro configurado no analisador")
        pontuacoes: list[Pontuacao] = []
        sucessos = 0
        ultima_falha: ErroFiltro | None = None
        for filtro in filtros:
            try:
                pontuacao = filtro.avaliar(mensagem)
            except ErroFiltro as erro:
                ultima_falha = erro
                self._registrar_erro(filtro, mensagem, erro)
                pontuacao = Pontuacao(filtro.nome, 0.0, "filtro falhou e foi ignorado")
            else:
                sucessos += 1
            finally:
                self._contar_avaliacao()
            pontuacoes.append(pontuacao)
        if sucessos == 0:
            raise ErroFiltro(f"todos os filtros falharam na mensagem #{mensagem.id}") from ultima_falha
        veredito = Veredito(mensagem.id, pontuacoes, self._limiar_suspeita, self._limiar_spam)
        self._notificar_observadores(veredito, mensagem)
        return veredito

    def analisar_lote(self, mensagens: Iterable[Mensagem], n_threads: int = 4) -> list[Veredito]:
        """Analisa várias mensagens em paralelo, devolvendo os vereditos **na ordem de entrada**.

        Usa ``ThreadPoolExecutor``; ``pool.map`` preserva a ordem dos resultados. O
        estado compartilhado (``erros`` e contador de avaliações) é protegido por
        ``Lock``. O ``with`` do executor espera todas as threads terminarem
        (encerramento limpo, sem threads soltas). O tempo total é medido por
        um ``Cronometro`` (gerenciador de contexto).
        """
        lista = list(mensagens)
        trabalhadores = exigir_inteiro(n_threads, "n_threads", minimo=1)
        with Cronometro() as cronometro:
            with ThreadPoolExecutor(max_workers=max(1, min(trabalhadores, len(lista)))) as pool:
                vereditos = list(pool.map(self.analisar, lista))
        self._tempo_ultimo_lote = cronometro.segundos
        return vereditos

    def __repr__(self) -> str:
        return (f"Analisador(filtros={[f.nome for f in self._filtros]}, "
                f"suspeita>={self._limiar_suspeita}, spam>={self._limiar_spam})")
