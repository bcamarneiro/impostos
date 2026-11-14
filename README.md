# Site dos impostos

Um site que explica os impostos em linguagem simples a quem trabalha por conta de outrem em
Portugal. Nome de trabalho; o definitivo propõe-se na fase do design.

Nesta fase o repositório tem só o conteúdo, em ficheiros JSON, e o validador que o confere.

## O que está onde

- `conteudo/regras.json`: as regras do validador (limite de palavras, jargão, palavras de opinião,
  domínios oficiais).
- `conteudo/guia.md`: como se escreve aqui.
- `conteudo/impostos/<id>.json`: uma ficha por imposto.
- `ferramentas/valida.py`: o validador.
- `testes/`: os testes do validador. São o portão do projecto.

## Validar

    python3 ferramentas/valida.py conteudo/impostos/iva.json

Sai com 0 e `OK 1 ficheiro(s)`, ou com 1 e uma linha por problema.

## Correr os testes

Na box do Hermes: `sh /opt/data/ferramentas/testa.sh testes/test_valida.py -q`

Noutro sítio: `uvx pytest testes/test_valida.py -q`
