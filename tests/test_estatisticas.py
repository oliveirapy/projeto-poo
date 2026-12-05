"""Testes de Estatisticas, incluindo o teste de concorrência determinístico."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from src.excecoes import ErroValidacao
from src.servicos.estatisticas import Estatisticas
from tests.falsos import (
    Canal,
    Classificacao,
    MensagemFalsa,
    PontuacaoFalsa,
    VereditoFalso,
    veredito_legitimo,
    veredito_spam,
)


def test_sem_registros_tudo_zerado() -> None:
    est = Estatisticas()
    assert est.total() == 0
    assert est.percentual_spam() == 0.0
    assert est.media_pontuacao() == 0.0
    assert est.filtros_mais_acionados() == []
    assert "Nenhuma mensagem" in est.resumo()


def test_registrar_calcula_totais_percentual_e_media() -> None:
    est = Estatisticas()
    est.registrar(veredito_spam(), Canal.EMAIL)
    est.registrar(veredito_spam(), Canal.SMS)
    est.registrar(veredito_legitimo(), Canal.EMAIL)
    est.registrar(veredito_legitimo(), Canal.COMENTARIO)

    assert est.total() == 4
    assert est.percentual_spam() == pytest.approx(50.0)
    assert est.media_pontuacao() == pytest.approx(2.5)
    assert est.por_canal() == {"EMAIL": 2, "SMS": 1, "COMENTARIO": 1}
    assert est.por_classificacao() == {"SPAM": 2, "LEGITIMA": 2}


def test_filtros_mais_acionados_ordena_por_contagem_e_depois_por_nome() -> None:
    est = Estatisticas()
    est.registrar(veredito_spam(), Canal.EMAIL)  # Palavras-chave + Links suspeitos
    est.registrar(
        VereditoFalso(Classificacao.SUSPEITA, [PontuacaoFalsa("Palavras-chave", 1.5)]),
        Canal.SMS,
    )
    est.registrar(veredito_legitimo(), Canal.SMS)  # filtro com valor 0 não conta

    assert est.filtros_mais_acionados(1) == [("Palavras-chave", 2)]
    assert est.filtros_mais_acionados(5) == [
        ("Palavras-chave", 2),
        ("Links suspeitos", 1),
    ]


def test_atualizar_usa_o_canal_da_mensagem() -> None:
    est = Estatisticas()
    mensagem = MensagemFalsa("m1", "a@b.com", Canal.SMS)
    est.atualizar(veredito_spam(), mensagem)
    assert est.por_canal() == {"SMS": 1}


def test_registrar_dados_invalidos_lanca_erro_validacao() -> None:
    est = Estatisticas()
    with pytest.raises(ErroValidacao):
        est.registrar(None, Canal.EMAIL)
    with pytest.raises(ErroValidacao):
        est.registrar(veredito_spam(), None)
    with pytest.raises(ErroValidacao):
        est.registrar(object(), Canal.EMAIL)  # sem os atributos de um veredito
    with pytest.raises(ErroValidacao):
        est.filtros_mais_acionados(0)
    assert est.total() == 0  # nada inválido foi contado


def test_registrar_de_varias_threads_nao_perde_contagens() -> None:
    """Teste de concorrência determinístico: total final = número de chamadas."""
    est = Estatisticas()
    n_threads, chamadas_por_thread = 8, 500

    def trabalho(_: int) -> None:
        for _ in range(chamadas_por_thread):
            est.registrar(veredito_spam(), Canal.EMAIL)

    with ThreadPoolExecutor(max_workers=n_threads) as pool:
        # list() força a espera e propaga qualquer exceção das threads.
        list(pool.map(trabalho, range(n_threads)))

    esperado = n_threads * chamadas_por_thread
    assert est.total() == esperado
    assert est.por_canal() == {"EMAIL": esperado}
    assert est.filtros_mais_acionados(2) == [
        ("Links suspeitos", esperado),
        ("Palavras-chave", esperado),
    ]
    assert est.media_pontuacao() == pytest.approx(5.0)


def test_limpar_zera_todos_os_contadores() -> None:
    est = Estatisticas()
    est.registrar(veredito_spam(), Canal.EMAIL)
    est.registrar(veredito_legitimo(), Canal.SMS)

    est.limpar()

    assert est.total() == 0
    assert est.percentual_spam() == 0.0
    assert est.media_pontuacao() == 0.0
    assert est.por_canal() == {}
    assert est.filtros_mais_acionados() == []
