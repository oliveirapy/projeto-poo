"""Testes da interface ``Observador`` (parte do Lorenzo)."""

import pytest

from src.dominio.mensagem import SMS
from src.dominio.observador import Observador


class _ObservadorFalso(Observador):
    """Guarda tudo o que recebe, para conferir a notificação."""

    def __init__(self) -> None:
        self.recebidos = []

    def atualizar(self, veredito, mensagem) -> None:
        self.recebidos.append((veredito, mensagem))


def test_observador_e_interface_nao_instanciavel():
    with pytest.raises(TypeError):
        Observador()


def test_observador_sem_atualizar_continua_abstrato():
    class Incompleto(Observador):
        pass

    with pytest.raises(TypeError):
        Incompleto()


def test_observador_concreto_recebe_veredito_e_mensagem():
    observador = _ObservadorFalso()
    mensagem = SMS("BANCO", "Cartão bloqueado", "12345")
    veredito = object()  # o Veredito real é do Miguel; aqui basta um objeto

    observador.atualizar(veredito, mensagem)

    assert observador.recebidos == [(veredito, mensagem)]
    assert isinstance(observador, Observador)
