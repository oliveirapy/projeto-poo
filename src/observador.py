"""Interface ``Observador`` do padrão Observer.

No SpamScan, o sujeito é o ``Analisador``: a cada ``Veredito`` gerado ele
chama :meth:`Observador.atualizar` em todos os observadores registrados
(``Estatisticas``, ``RegistroDeAnalise`` e ``Cronometro``), sem conhecer as
classes concretas.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.dominio.mensagem import Mensagem
    from src.dominio.veredito import Veredito


class Observador(ABC):
    """Interface (só método abstrato) de quem quer ser avisado a cada análise.

    Observadores usados em ``analisar_lote`` podem ser chamados por várias
    threads ao mesmo tempo; por isso, quem guarda estado compartilhado deve
    protegê-lo com ``Lock``.
    """

    @abstractmethod
    def atualizar(self, veredito: Veredito, mensagem: Mensagem) -> None:
        """Chamado pelo sujeito logo após a análise de uma mensagem.

        Args:
            veredito: resultado da análise.
            mensagem: a mensagem que foi analisada.
        """
