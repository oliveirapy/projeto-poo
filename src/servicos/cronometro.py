"""``Cronometro``: gerenciador de contexto que mede o tempo de um bloco."""
from __future__ import annotations

import time
from types import TracebackType


class Cronometro:
    """Mede quanto tempo um bloco ``with`` leva.

    Uso::

        with Cronometro() as cron:
            ...  # trabalho a medir
        print(cron.segundos)
    """

    def __init__(self) -> None:
        self._inicio: float | None = None
        self._fim: float | None = None

    def __enter__(self) -> "Cronometro":
        self._inicio = time.perf_counter()
        self._fim = None
        return self

    def __exit__(
        self,
        tipo: type[BaseException] | None,
        valor: BaseException | None,
        traco: TracebackType | None,
    ) -> bool:
        self._fim = time.perf_counter()
        return False  # nunca engole exceções do bloco

    @property
    def segundos(self) -> float:
        """Tempo decorrido (parcial se o bloco ainda está aberto; 0 se nunca iniciado)."""
        if self._inicio is None:
            return 0.0
        fim = self._fim if self._fim is not None else time.perf_counter()
        return fim - self._inicio

    def __str__(self) -> str:
        return f"{self.segundos * 1000:.2f} ms"

    def __repr__(self) -> str:
        return f"Cronometro(segundos={self.segundos:.6f})"
