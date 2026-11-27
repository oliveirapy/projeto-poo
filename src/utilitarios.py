"""Funções auxiliares de validação e normalização de texto."""
from __future__ import annotations

import math
import unicodedata
from typing import Any

from src.excecoes import ErroValidacao


def normalizar(texto: str) -> str:
    """Converte para minúsculas e remove acentos ("Promoção" -> "promocao")."""
    decomposto = unicodedata.normalize("NFKD", texto)
    sem_acento = "".join(c for c in decomposto if not unicodedata.combining(c))
    return sem_acento.lower()


def exigir_texto(valor: Any, campo: str, *, permitir_vazio: bool = False) -> str:
    """Garante que ``valor`` é ``str`` (e não vazio, salvo se permitido)."""
    if not isinstance(valor, str):
        raise ErroValidacao(f"{campo} deve ser texto (recebido: {type(valor).__name__})")
    limpo = valor.strip()
    if not limpo and not permitir_vazio:
        raise ErroValidacao(f"{campo} não pode ser vazio")
    return limpo


def exigir_numero(
    valor: Any,
    campo: str,
    *,
    minimo: float | None = None,
    maximo: float | None = None,
    minimo_exclusivo: bool = False,
) -> float:
    """Garante número real (``bool`` não vale) dentro do intervalo informado."""
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        raise ErroValidacao(f"{campo} deve ser numérico (recebido: {valor!r})")
    if math.isnan(valor) or math.isinf(valor):
        raise ErroValidacao(f"{campo} deve ser um número finito")
    if minimo is not None:
        if valor < minimo or (minimo_exclusivo and valor == minimo):
            relacao = ">" if minimo_exclusivo else ">="
            raise ErroValidacao(f"{campo} deve ser {relacao} {minimo} (recebido: {valor})")
    if maximo is not None and valor > maximo:
        raise ErroValidacao(f"{campo} deve ser <= {maximo} (recebido: {valor})")
    return float(valor)


def exigir_inteiro(valor: Any, campo: str, *, minimo: int | None = None) -> int:
    """Garante inteiro (``bool`` não vale) maior ou igual a ``minimo``."""
    if isinstance(valor, bool) or not isinstance(valor, int):
        raise ErroValidacao(f"{campo} deve ser inteiro (recebido: {valor!r})")
    if minimo is not None and valor < minimo:
        raise ErroValidacao(f"{campo} deve ser >= {minimo} (recebido: {valor})")
    return valor


def exigir_bool(valor: Any, campo: str) -> bool:
    """Garante que ``valor`` é exatamente ``True`` ou ``False``."""
    if not isinstance(valor, bool):
        raise ErroValidacao(f"{campo} deve ser booleano (recebido: {valor!r})")
    return valor
