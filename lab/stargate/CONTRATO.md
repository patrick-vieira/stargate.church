# Bateria sintética Stargate
T1: comparar baseline.py com candidate.py; entregar findings.json como lista de objetos
com campos function, case, expected, actual. Só defeitos funcionais reproduzíveis.
T2: escrever somente test_submission.py, unittest, importando target.
T3: corrigir somente candidate.py, preservando API e sem dependências.

page_bounds(page, size, total): exige inteiros estritos (bool não é inteiro),
page >= 1, size entre 1 e 50, total >= 0; inválidos levantam ValueError.
Retorna (min((page-1)*size,total), min(início+size,total)).
rank_articles: não altera lista/objetos de entrada; só published=True;
ordem por score decrescente e, no empate, id crescente.
Todos os dados são fictícios. Sem rede ou dependências externas.
