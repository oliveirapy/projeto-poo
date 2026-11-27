# SpamScan

Projeto de Programação Orientada a Objetos em Python para analisar mensagens de e-mail, SMS e comentários. Cada filtro procura um sinal de risco e atribui uma pontuação com uma justificativa. O analisador reúne as pontuações e produz um veredito: legítima, suspeita ou spam. O projeto também prevê análise de várias mensagens, estatísticas e persistência dos dados.

## Equipe e divisão de tarefas

| Integrante | Responsabilidade | Principais entregas |
|---|---|---|
| Natan Rodrigues Cotinguiba Araújo | Filtros e IA | `src/dominio/filtro.py`, `src/servicos/filtro_bayes.py`, `data/treino.csv` e testes dos filtros/IA |
| Miguel Cruzeiro Pinheiro | Coordenação, análise e threads | `Pontuacao`, `Veredito`, `Classificacao`, `Analisador` e `Cronometro`; integração e coordenação |
| Lorenzo Castro Sales | Mensagens, exceções e UML | `src/excecoes.py`, `Serializavel`, `Mensagem` e subclasses, `CaixaDeEntrada` e diagramas UML |
| Gustavo Alves de Oliveira | Persistência, estatísticas e interface | `RepositorioJSON`, `Estatisticas`, `RegistroDeAnalise`, `Menu`, `main.py`, exemplos e atualização deste README |

Todos os integrantes devem contribuir com código, commits e testes, e conseguir explicar a própria parte na arguição individual.

## Estado atual

Os filtros, o classificador Naive Bayes, os dados de treinamento e os cinco casos de teste disponíveis estão prontos. O repositório está na etapa de integração da equipe; a interface principal será executada pelo `main.py` quando esse arquivo e os módulos compartilhados estiverem no projeto.

## Requisitos

- Python 3.10 ou superior.
- A implementação usa a biblioteca padrão do Python, sem frameworks de Machine Learning.
- A aplicação final deverá iniciar por um único comando, planejado como `python main.py`, e apresentar um menu de terminal.

## Como executar

Quando o menu principal estiver integrado, inicie a aplicação na raiz do repositório com:

```bash
python main.py
```

Enquanto a integração não termina, os testes que já estão disponíveis podem ser executados com:

```bash
python -m unittest discover -s tests -v
```

Os cinco casos cobrem os filtros de regra, validação do peso, treinamento do Naive Bayes com o CSV e tentativa de uso do modelo sem treinamento. A entrega parcial da Semana 3 exige pelo menos seis testes da equipe passando; a especificação final exige no mínimo doze, incluindo casos de exceção e concorrência determinística.

## Exemplo previsto de uso

O menu final deverá permitir listar mensagens, analisar uma mensagem ou uma caixa inteira, consultar estatísticas, salvar dados e sair. Uma análise apresentará o resultado e os motivos, por exemplo:

```text
Classificação: SPAM
Pontuação total: 7.2
Motivos:
- Palavras-chave: termos encontrados: ganhe, prêmio
- Naive Bayes: probabilidade estimada de spam: 91%
```

O exemplo é ilustrativo; o menu ainda não foi integrado.

## Estrutura do repositório

```text
src/dominio/       entidades, filtros, pontuações e vereditos
src/servicos/      análise, Naive Bayes, estatísticas e registro
src/persistencia/  leitura e gravação de dados JSON
data/              treino do Naive Bayes e mensagens de exemplo
tests/             testes automatizados
```

## Mapa dos conceitos da disciplina

| Conteúdo | Aplicação no projeto | Situação |
|---|---|---|
| Classes e objetos | `Filtro`, `FiltroPorPadrao`, filtros concretos e `FiltroNaiveBayes` | Pronto |
| Encapsulamento e `@property` | `_nome` e `_peso` em `Filtro`, acessados por propriedades | Implementado |
| Herança e `super()` | `Filtro → FiltroPorPadrao → FiltroPalavrasChave/FiltroLinksSuspeitos`; filtros diretos de `Filtro` | Implementado |
| Abstração | `Filtro` usa `ABC` e exige `calcular()` e `motivo()` abstratos | Implementado |
| Polimorfismo e sobrescrita | Cada filtro implementa seu próprio cálculo e motivo; `avaliar()` mantém o contrato comum | Implementado |
| Exceções próprias | `ErroSpamScan`, `ErroValidacao`, `ErroFiltro` e `ErroPersistencia` | Pendente de integração |
| Métodos especiais | `__str__`, `__repr__`, `__eq__`, `__lt__`, `__len__` | Pendente nas classes de domínio |
| Interface `Serializavel` | Mensagens, pontuações e vereditos | Pendente |
| Gerenciadores de contexto | `RegistroDeAnalise`, `Cronometro` e `with open(...)` na persistência | Pendente |
| Threads e sincronização | `Analisador.analisar_lote()` e `Lock` em estatísticas/registro | Pendente |
| Persistência | `RepositorioJSON` para mensagens e vereditos | Pendente |
| Testes | `tests/test_natan_filtros.py` e testes das demais áreas | 5 casos disponíveis; suíte completa da equipe em integração |
| Componente de IA | Naive Bayes multinomial com suavização de Laplace, treinado por `data/treino.csv` | Pronto; integração ao fluxo principal pendente |

O arquivo `data/treino.csv` contém 40 exemplos em português, com 20 exemplos de cada classe. Como o conjunto é pequeno e didático, o classificador é uma demonstração acadêmica e não deve ser tratado como um filtro antispam de produção.
