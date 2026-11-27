"""Interface do padrão Observer usada pelo Analisador do SpamScan."""

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from src.dominio.mensagem import Mensagem
    from src.dominio.veredito import Veredito


class Observador(ABC):
    """Interface de quem quer ser avisado a cada análise concluída.

    O Analisador (sujeito) chama atualizar() em todos os observadores
    registrados sempre que gera um Veredito, sem conhecer as classes
    concretas que recebem o aviso.
    """

    @abstractmethod
    def atualizar(self, veredito: "Veredito", mensagem: "Mensagem") -> None:
        """Recebe o veredito calculado para a mensagem analisada."""
