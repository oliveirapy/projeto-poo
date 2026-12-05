"""Testes das opções do menu que usam remover_filtro, configurar_limiares, buscar, etc."""

import os
from unittest import mock

import main
from main import RAIZ, Menu, montar_analisador
from src.persistencia.repositorio import RepositorioJSON
from src.servicos.estatisticas import Estatisticas


def _executar(entradas: list[str]) -> tuple[str, Menu, object]:
    """Roda o Menu com entradas roteirizadas; devolve (saida, menu, analisador)."""
    fila = iter(entradas + ["0"])
    saidas: list[str] = []
    analisador = montar_analisador()
    menu = Menu(analisador, Estatisticas(), RepositorioJSON(RAIZ),
                entrada=lambda _pergunta: next(fila), saida=saidas.append)
    anterior = os.getcwd()
    os.chdir(RAIZ)  # os caminhos de data/ são relativos à raiz do projeto
    try:
        menu.executar()
    finally:
        os.chdir(anterior)
    return "\n".join(saidas), menu, analisador


def test_buscar_encontra_por_termo_e_avisa_quando_nao_acha() -> None:
    saida, _, _ = _executar(["1", "7", "PIX", "7", "zzzzqq", "7", "  "])
    assert "1 mensagem(ns) encontrada(s)." in saida
    assert "Nenhuma mensagem contém 'zzzzqq'." in saida
    assert "Nenhum valor informado." in saida


def test_listar_por_canal_aceita_acento_e_rejeita_canal_invalido() -> None:
    saida, _, _ = _executar(["1", "8", "Comentário", "8", "fax"])
    assert "mensagem(ns) do canal COMENTARIO." in saida
    assert "Canal inválido: 'fax'" in saida


def test_remover_filtro_por_numero_e_por_nome_invalido() -> None:
    saida, _, analisador = _executar(["10", "2", "10", "nada"])
    assert "Filtro 'Links suspeitos' removido. Restam 4 filtro(s)." in saida
    assert "Erro: filtro 'nada' não encontrado" in saida
    assert "Links suspeitos" not in [f.nome for f in analisador.filtros]


def test_ajustar_limiares_valida_a_entrada_sem_derrubar_o_programa() -> None:
    saida, _, analisador = _executar(["11", "3", "8", "11", "abc", "11", "20", "10"])
    assert (analisador.limiar_suspeita, analisador.limiar_spam) == (3.0, 8.0)  # 1º ajuste valeu
    assert "Número inválido: 'abc'." in saida
    assert "Erro:" in saida  # suspeita 20 >= spam 10 é recusado pelo Analisador
    assert "Até logo!" in saida


def test_remover_mensagem_tira_da_caixa_e_o_lote_usa_o_novo_tamanho() -> None:
    saida, menu, _ = _executar(["1", "9", "msg-001", "4", "5"])
    assert "Mensagem msg-001 removida. Restam 30 na caixa." in saida
    assert "30 mensagens analisadas" in saida
    assert "Avaliações de filtro realizadas: 150" in saida  # 30 mensagens x 5 filtros
    assert "ms." in saida  # tempo do lote, medido pelo Cronometro


def test_main_desliga_os_observadores_ao_sair() -> None:
    criados = []

    class MenuFalso:
        def __init__(self, analisador, *_args) -> None:
            criados.append(analisador)

        def executar(self) -> None:
            assert len(criados[0]._observadores) == 2  # ligados durante o menu

    with mock.patch.object(main, "Menu", MenuFalso), \
            mock.patch.object(main, "ARQUIVO_LOG", RAIZ / "data" / "teste_menu.log"):
        try:
            assert main.main() == 0
        finally:
            (RAIZ / "data" / "teste_menu.log").unlink(missing_ok=True)
    assert criados[0]._observadores == []  # removidos no finally
