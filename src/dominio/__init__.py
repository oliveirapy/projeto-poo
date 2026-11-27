"""Camada de domínio do SpamScan: entidades, hierarquias, classes abstratas e interfaces."""
from src.dominio.caixa import CaixaDeEntrada
from src.dominio.filtro import (
    Filtro,
    FiltroExcessoMaiusculas,
    FiltroLinksSuspeitos,
    FiltroPalavrasChave,
    FiltroPorPadrao,
    FiltroRemetenteBloqueado,
)
from src.dominio.mensagem import SMS, Canal, Comentario, Email, Mensagem
from src.dominio.pontuacao import Pontuacao
from src.dominio.serializavel import Serializavel
from src.dominio.veredito import Classificacao, Veredito

__all__ = [
    "CaixaDeEntrada", "Canal", "Classificacao", "Comentario", "Email", "Filtro",
    "FiltroExcessoMaiusculas", "FiltroLinksSuspeitos", "FiltroPalavrasChave",
    "FiltroPorPadrao", "FiltroRemetenteBloqueado", "Mensagem", "Pontuacao",
    "SMS", "Serializavel", "Veredito",
]
