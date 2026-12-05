"""Testes de Pontuacao, Veredito, Analisador (com threads) e Cronometro (Miguel).

Usam filtros falsos (subclasses de ``Filtro``) para não depender dos filtros reais.
Rodar com: python -m pytest tests/   (ou python -m unittest discover tests)
"""
import time
import unittest

from src.dominio import Classificacao, Comentario, Filtro, Mensagem, Pontuacao, Serializavel, Veredito
from src.excecoes import ErroFiltro, ErroValidacao
from src.servicos import Analisador, Cronometro


class FiltroFalso(Filtro):
    """Filtro de teste: intensidade fixa; pode demorar de forma irregular para embaralhar as threads."""

    def __init__(self, nome: str, intensidade: float, peso: float = 50.0, atraso: bool = False) -> None:
        super().__init__(nome, peso)
        self._intensidade = intensidade
        self._atraso = atraso

    def calcular(self, mensagem: Mensagem) -> float:
        if self._atraso:
            time.sleep(0.002 * (sum(map(ord, mensagem.id)) % 4))     # termina fora de ordem de propósito
        return self._intensidade

    def motivo(self, mensagem: Mensagem) -> str:
        return f"{self.nome} acionado"

    def avaliar(self, mensagem: Mensagem) -> Pontuacao:
        """Pontos = intensidade x peso, sem depender de como ``Filtro.avaliar`` interpreta ``calcular``."""
        intensidade = self.calcular(mensagem)
        return Pontuacao(self.nome, round(self.peso * intensidade, 2), self.motivo(mensagem))


class FiltroComErro(Filtro):
    """Filtro que sempre falha com ``ErroFiltro``."""

    def calcular(self, mensagem: Mensagem) -> float:
        raise ErroFiltro("filtro mal configurado")

    def motivo(self, mensagem: Mensagem) -> str:
        return ""


def mensagens(n: int) -> list[Mensagem]:
    return [Comentario(f"user{i}", f"mensagem número {i}", "YouTube") for i in range(n)]


class TestPontuacaoEVeredito(unittest.TestCase):
    def test_soma_gera_classificacao_correta_nos_tres_limiares(self):
        def veredito(valor: float) -> Veredito:
            return Veredito(1, [Pontuacao("f", valor)])
        self.assertIs(veredito(29.9).classificacao, Classificacao.LEGITIMA)
        self.assertIs(veredito(30).classificacao, Classificacao.SUSPEITA)
        self.assertIs(veredito(59.9).classificacao, Classificacao.SUSPEITA)
        self.assertIs(veredito(60).classificacao, Classificacao.SPAM)
        soma = Veredito(1, [Pontuacao("a", 70), Pontuacao("b", 80)])
        self.assertEqual(soma.total, 100.0)                       # total limitado a 100
        self.assertTrue(soma.motivos()[0].startswith("b"))        # mais relevante primeiro

    def test_validacoes_lancam_erro_validacao(self):
        with self.assertRaises(ErroValidacao):
            Pontuacao("f", -1)
        with self.assertRaises(ErroValidacao):
            Veredito(1, [], limiar_suspeita=70, limiar_spam=60)
        with self.assertRaises(ErroValidacao):
            Veredito(1, ["não é pontuação"])  # type: ignore[list-item]

    def test_serializavel_str_e_ordenacao(self):
        p = Pontuacao("f", 12.5, "motivo")
        v = Veredito(3, [p])
        self.assertIsInstance(p, Serializavel)
        self.assertIsInstance(v, Serializavel)
        self.assertEqual(Pontuacao.de_dict(p.para_dict()), p)
        self.assertEqual(Veredito.de_dict(v.para_dict()), v)
        self.assertLess(Pontuacao("a", 1), Pontuacao("b", 2))
        self.assertLess(Veredito(1, []), v)
        self.assertIn("motivo", str(v))


class TestAnalisador(unittest.TestCase):
    def test_lote_com_threads_igual_ao_sequencial_e_na_mesma_ordem(self):
        """Teste de concorrência determinístico."""
        filtros = [FiltroFalso("a", 0.9, atraso=True), FiltroFalso("b", 0.2, atraso=True)]
        lote = mensagens(60)
        sequencial = Analisador(filtros)
        paralelo = Analisador(filtros)
        esperado = [sequencial.analisar(m) for m in lote]
        obtido = paralelo.analisar_lote(lote, n_threads=8)
        self.assertEqual(obtido, esperado)                                        # mesmos vereditos...
        self.assertEqual([v.mensagem_id for v in obtido], [m.id for m in lote])   # ...na mesma ordem
        self.assertEqual(paralelo.total_avaliacoes, len(lote) * len(filtros))     # Lock: nenhuma contagem perdida
        self.assertGreater(paralelo.tempo_ultimo_lote, 0)                         # Cronometro usado no lote

    def test_filtro_com_erro_filtro_nao_derruba_a_analise_e_o_erro_e_registrado(self):
        analisador = Analisador([FiltroFalso("bom", 1.0), FiltroComErro("ruim", 10)])
        veredito = analisador.analisar(mensagens(1)[0])
        self.assertEqual(veredito.total, 50.0)              # só o filtro bom pontuou
        self.assertEqual(len(analisador.erros), 1)
        self.assertIn("ruim", analisador.erros[0])
        self.assertIn("filtro mal configurado", analisador.erros[0])
        self.assertEqual(analisador.total_avaliacoes, 2)    # o finally contou as duas tentativas

    def test_erros_de_filtro_registrados_com_seguranca_em_varias_threads(self):
        analisador = Analisador([FiltroFalso("bom", 1.0), FiltroComErro("ruim", 10)])
        lote = mensagens(40)
        vereditos = analisador.analisar_lote(lote, n_threads=8)
        self.assertEqual(len(vereditos), 40)
        self.assertEqual(len(analisador.erros), 40)         # um erro por mensagem, nenhum perdido
        self.assertEqual(analisador.total_avaliacoes, 80)

    def test_todos_os_filtros_falhando_relanca_com_causa(self):
        with self.assertRaises(ErroFiltro) as contexto:
            Analisador([FiltroComErro("ruim", 10)]).analisar(mensagens(1)[0])
        self.assertIsInstance(contexto.exception.__cause__, ErroFiltro)

    def test_configuracao_de_filtros_e_limiares(self):
        analisador = Analisador([FiltroFalso("a", 0.5)])           # 25 pontos
        mensagem = mensagens(1)[0]
        self.assertIs(analisador.analisar(mensagem).classificacao, Classificacao.LEGITIMA)
        analisador.configurar_limiares(20, 40)
        self.assertIs(analisador.analisar(mensagem).classificacao, Classificacao.SUSPEITA)
        with self.assertRaises(ErroFiltro):
            analisador.adicionar_filtro(FiltroFalso("a", 0.1))      # nome repetido
        analisador.remover_filtro("a")
        with self.assertRaises(ErroFiltro):
            analisador.analisar(mensagem)                           # sem filtros
        with self.assertRaises(ErroFiltro):
            analisador.remover_filtro("a")                          # já removido

    def test_n_threads_invalido(self):
        with self.assertRaises(ErroValidacao):
            Analisador([FiltroFalso("a", 0.5)]).analisar_lote(mensagens(2), n_threads=0)


class TestCronometro(unittest.TestCase):
    def test_mede_o_bloco_e_nao_engole_excecoes(self):
        with Cronometro() as cron:
            time.sleep(0.02)
        self.assertGreaterEqual(cron.segundos, 0.02)
        parado = cron.segundos
        time.sleep(0.01)
        self.assertEqual(cron.segundos, parado)                     # parou ao sair do with
        with self.assertRaises(ValueError):
            with Cronometro():
                raise ValueError("erro dentro do bloco")


if __name__ == "__main__":
    unittest.main()
