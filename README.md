# SpamScan

Analisador de mensagens suspeitas (e-mail, SMS e comentários) escrito em Python, feito para a disciplina de **Programação Orientada a Objetos**.

Cada mensagem passa por um conjunto de filtros independentes. Cada filtro devolve uma **pontuação** e um **motivo** em texto. O analisador soma as pontuações e emite um **veredito**: `LEGÍTIMA`, `SUSPEITA` ou `SPAM`, sempre mostrando por que chegou a essa conclusão.

O projeto tem duas interfaces sobre o mesmo núcleo: um **menu de terminal** e uma **interface web local** (Flask).

> **Aviso:** o classificador Naive Bayes é treinado com apenas 40 frases didáticas. Este é um projeto acadêmico e não deve ser usado como antispam real.

## Funcionalidades

- Três tipos de mensagem: `Email`, `SMS` e `Comentario`.
- Cinco filtros: palavras-chave, links suspeitos, excesso de maiúsculas, remetente bloqueado e Naive Bayes.
- Veredito explicável, com a lista de motivos de cada filtro acionado.
- Análise de uma mensagem ou da caixa inteira, em paralelo com múltiplas threads.
- Estatísticas acumuladas: percentual de spam, pontuação média, contagem por canal e filtros mais acionados.
- Persistência em JSON (caixa de entrada e vereditos) e log de análises em arquivo.
- Interface web local e menu de terminal.

## Requisitos

- Python 3.10 ou superior
- Flask (interface web)
- pytest (testes)

Não há dependências de Machine Learning: o Naive Bayes é implementado do zero, com a biblioteca padrão.

## Instalação

```bash
git clone (https://github.com/oliveirapy/projeto-poo.git
cd projeto-poo

python -m venv .venv
source .venv/bin/activate        # Linux/macOS
# .\.venv\Scripts\Activate.ps1   # Windows PowerShell

pip install -r requirements.txt
```

## Como executar

### Interface web

```bash
python web_app.py
```

Abra <http://127.0.0.1:5000> no navegador. Na página é possível carregar as mensagens de exemplo, analisar uma mensagem ou a caixa toda, buscar mensagens por termo e filtrar por canal, remover mensagens, remover filtros do analisador (e restaurá-los), ajustar os limiares de classificação, consultar as estatísticas e salvar os resultados na pasta `data/`. O servidor escuta apenas em `127.0.0.1`, ou seja, só é acessível no próprio computador. Use `Ctrl+C` para encerrar.

### Menu de terminal

```bash
python main.py
```

```text
1) Carregar mensagens de exemplo
2) Listar mensagens
3) Analisar uma mensagem
4) Analisar a caixa inteira
5) Mostrar estatísticas
6) Salvar caixa e vereditos
7) Buscar mensagens por termo
8) Listar mensagens de um canal
9) Remover uma mensagem da caixa
10) Remover um filtro do analisador
11) Ajustar limiares de classificação
0) Sair
```

Exemplo de resultado ao analisar uma mensagem:

```text
Classificação: SPAM
Pontuação total: 12.2
Motivos:
- Palavras-chave: termos encontrados: ...
- Naive Bayes: probabilidade estimada de spam: ...
```

### Testes

```bash
python -m pytest tests/ -v
```

## Como a classificação funciona

Cada filtro tem um peso e contribui com até esse valor. A soma das pontuações é comparada com dois limiares:

| Pontuação total | Classificação |
|---|---|
| abaixo de 5 | Legítima |
| de 5 a menos de 10 | Suspeita |
| 10 ou mais | Spam |

Os limiares ficam em `main.py` (`LIMIAR_SUSPEITA` e `LIMIAR_SPAM`) e podem ser ajustados.

| Filtro | O que procura | Peso padrão |
|---|---|---|
| `FiltroPalavrasChave` | Termos típicos de golpe ("prêmio", "ganhe", "renda extra"...) | 3,0 |
| `FiltroLinksSuspeitos` | Encurtadores de URL e links duvidosos | 3,0 |
| `FiltroExcessoMaiusculas` | Proporção alta de letras maiúsculas | 2,0 |
| `FiltroRemetenteBloqueado` | Remetentes de uma lista de bloqueio | 4,0 |
| `FiltroNaiveBayes` | Probabilidade de spam aprendida de `data/treino.csv` | 4,0 |

O **Naive Bayes** é multinomial, com suavização de Laplace, e é treinado a cada inicialização a partir de `data/treino.csv` (40 exemplos em português, 20 por classe).

## Arquitetura

```text
.
├── main.py              # menu de terminal e montagem do analisador
├── web_app.py           # interface web local (Flask)
├── src/
│   ├── excecoes.py      # ErroSpamScan, ErroValidacao, ErroFiltro, ErroPersistencia
│   ├── utilitarios.py   # funções de validação
│   ├── dominio/         # mensagens, caixa, filtros, pontuação, veredito, interfaces
│   ├── servicos/        # analisador, Naive Bayes, estatísticas, registro, cronômetro
│   └── persistencia/    # RepositorioJSON
├── templates/           # página HTML da interface web
├── static/              # CSS
├── data/                # treino.csv e mensagens_exemplo.json
└── tests/               # testes automatizados
```

Fluxo básico:

```text
Mensagem ──► Analisador ──► Filtro 1 ─┐
                │           Filtro 2 ─┤──► Pontuações ──► Veredito
                │           ...       ┘
                └──► Observadores (Estatísticas, RegistroDeAnalise)
```

## Conceitos de POO aplicados

| Conceito | Onde aparece |
|---|---|
| Abstração | `Filtro`, `Serializavel` e `Observador` são classes abstratas (`ABC`) |
| Herança e `super()` | `Filtro → FiltroPorPadrao → FiltroPalavrasChave / FiltroLinksSuspeitos`; `Mensagem → Email / SMS / Comentario` |
| Polimorfismo | Cada filtro implementa seu próprio `calcular()` e `motivo()`; o `Analisador` trata todos igualmente |
| Encapsulamento e `@property` | Atributos privados (`_nome`, `_peso`...) expostos por propriedades |
| Composição | `Veredito` é composto por objetos `Pontuacao`; `CaixaDeEntrada` guarda `Mensagem` |
| Exceções próprias | Hierarquia iniciada em `ErroSpamScan` |
| Métodos especiais | `__str__`, `__repr__`, `__eq__`, `__len__`, `__iter__` e outros |
| Interface `Serializavel` | `para_dict()` / `de_dict()` em mensagens, pontuações e vereditos |
| Padrão Observer | `Analisador` avisa `Estatisticas` e `RegistroDeAnalise` a cada veredito |
| Gerenciadores de contexto | `RegistroDeAnalise` e `Cronometro` usados com `with` |
| Threads e sincronização | `Analisador.analisar_lote()` e `Lock` em estatísticas e registro |
| Persistência | `RepositorioJSON`, com gravação segura (arquivo temporário) |

## Arquivos gerados

Ao usar o programa, são criados em `data/` (já ignorados pelo `.gitignore`):

- `analises.log`: uma linha por análise realizada;
- `caixa_salva.json`: caixa de entrada salva;
- `vereditos.json`: vereditos salvos.

## Equipe

| Integrante | Responsabilidade |
|---|---|
| Natan Rodrigues Cotinguiba Araújo | Filtros, componente de IA (Naive Bayes) e interfaces (menu e web) |
| Gustavo Alves de Oliveira | Coordenação, análise e threads (`Pontuacao`, `Veredito`, `Analisador`, `Cronometro`) e `main.py` |
| Lorenzo Castro Sales | Mensagens, exceções, `Serializavel`, caixa de entrada e UML |
| Miguel Cruzeiro Pinheiro | Persistência, estatísticas, registro, exemplos e `main.py` e coordenação|
