"""Testes da parte do Natan: filtros de regra e classificador Naive Bayes."""

from pathlib import Path
import sys
from types import ModuleType
import unittest


ROOT = Path(__file__).resolve().parents[1]


def _preparar_dependencias_ausentes() -> None:
    """Fornece substitutos mínimos até os módulos da equipe serem integrados.

    Quando src/excecoes.py e src/dominio/pontuacao.py forem criados, os testes
    importarão automaticamente as implementações reais.
    """
    caminho_excecoes = ROOT / "src" / "excecoes.py"
    if not caminho_excecoes.exists():
        modulo = ModuleType("src.excecoes")

        class ErroValidacao(Exception):
            """Substituto de teste para erro de entrada inválida."""

        class ErroFiltro(Exception):
            """Substituto de teste para erro durante a avaliação de filtro."""

        modulo.ErroValidacao = ErroValidacao
        modulo.ErroFiltro = ErroFiltro
        sys.modules["src.excecoes"] = modulo

    caminho_pontuacao = ROOT / "src" / "dominio" / "pontuacao.py"
    if not caminho_pontuacao.exists():
        modulo = ModuleType("src.dominio.pontuacao")

        class Pontuacao:
            """Substituto mínimo: guarda os três valores devolvidos pelo filtro."""

            def __init__(self, filtro: str, valor: float, motivo: str) -> None:
                self.filtro = filtro
                self.valor = valor
                self.motivo = motivo

        modulo.Pontuacao = Pontuacao
        sys.modules["src.dominio.pontuacao"] = modulo


_preparar_dependencias_ausentes()

from src.dominio.filtro import (  # noqa: E402
    FiltroExcessoMaiusculas,
    FiltroLinksSuspeitos,
    FiltroPalavrasChave,
    FiltroRemetenteBloqueado,
)
from src.excecoes import ErroFiltro, ErroValidacao  # noqa: E402
from src.servicos.filtro_bayes import FiltroNaiveBayes  # noqa: E402


class MensagemFalsa:
    """Mensagem pequena para testar os filtros sem depender da classe da equipe."""

    def __init__(self, texto: str, remetente: str = "pessoa@example.com") -> None:
        self._texto = texto
        self._remetente = remetente

    def texto_analisavel(self) -> str:
        return self._texto

    @property
    def remetente(self) -> str:
        return self._remetente


class TestFiltrosDeRegra(unittest.TestCase):
    def test_palavras_chave_pontua_termos_e_respeita_peso(self) -> None:
        filtro = FiltroPalavrasChave(peso=3.0)
        suspeita = filtro.avaliar(MensagemFalsa("GANHE um prêmio grátis agora"))
        legitima = filtro.avaliar(MensagemFalsa("Reunião da turma amanhã"))

        self.assertGreater(suspeita.valor, legitima.valor)
        self.assertLessEqual(suspeita.valor, filtro.peso)
        self.assertIn("Termos encontrados", suspeita.motivo)
        self.assertEqual(legitima.valor, 0.0)

    def test_outros_filtros_de_regra(self) -> None:
        filtro_links = FiltroLinksSuspeitos(peso=3.0)
        link_suspeito = filtro_links.avaliar(
            MensagemFalsa("Resgate seu prêmio em https://bit.ly/premio")
        )
        link_comum = filtro_links.avaliar(
            MensagemFalsa("Material disponível em https://ufcat.edu.br/aula")
        )
        self.assertGreater(link_suspeito.valor, link_comum.valor)
        self.assertIn("encurtador", link_suspeito.motivo)

        filtro_caixa_alta = FiltroExcessoMaiusculas(peso=2.0)
        gritada = filtro_caixa_alta.avaliar(MensagemFalsa("GANHE SEU PRÊMIO AGORA"))
        normal = filtro_caixa_alta.avaliar(MensagemFalsa("Segue o material da aula"))
        self.assertGreater(gritada.valor, normal.valor)

        bloqueados = FiltroRemetenteBloqueado({"golpe@example.com"})
        bloqueado = bloqueados.avaliar(
            MensagemFalsa("Olá", remetente="GOLPE@EXAMPLE.COM")
        )
        comum = bloqueados.avaliar(
            MensagemFalsa("Olá", remetente="amigo@example.com")
        )
        self.assertEqual(bloqueado.valor, bloqueados.peso)
        self.assertEqual(comum.valor, 0.0)

    def test_peso_invalido_gera_erro_de_validacao(self) -> None:
        with self.assertRaises(ErroValidacao):
            FiltroPalavrasChave(peso=0)


class TestFiltroNaiveBayes(unittest.TestCase):
    def test_treina_com_csv_e_distingue_exemplos(self) -> None:
        filtro = FiltroNaiveBayes(peso=4.0)
        filtro.treinar_csv(ROOT / "data" / "treino.csv")

        prob_spam = filtro.probabilidade_spam("ganhe dinheiro agora e resgate seu prêmio")
        prob_legitima = filtro.probabilidade_spam("reunião do grupo amanhã na sala")

        self.assertGreater(prob_spam, 0.5)
        self.assertLess(prob_legitima, 0.5)

        pontuacao = filtro.avaliar(MensagemFalsa("ganhe dinheiro agora e resgate seu prêmio"))
        self.assertGreater(pontuacao.valor, 0.0)
        self.assertLessEqual(pontuacao.valor, filtro.peso)
        self.assertIn("Probabilidade estimada", pontuacao.motivo)

    def test_naive_bayes_sem_treinamento_gera_erro(self) -> None:
        filtro = FiltroNaiveBayes()
        with self.assertRaises(ErroFiltro):
            filtro.probabilidade_spam("ganhe um prêmio")

    def test_treinamento_exige_exemplos_das_duas_classes(self) -> None:
        filtro = FiltroNaiveBayes()
        exemplos_so_de_spam = [
            ("ganhe um prêmio", "spam"),
            ("resgate sua oferta", "spam"),
        ]

        with self.assertRaises(ErroValidacao):
            filtro.treinar(exemplos_so_de_spam)


if __name__ == "__main__":
    unittest.main()
