# Séries editoriais do museu

Os seis grafos ficam versionados em `core/dados/grafos/`. A importação é
repetível; cada sala criada pela primeira vez entra **publicada**, desde que
tenha pelo menos uma fonte (as seis salas reais são validadas com fontes
obrigatórias):

```sh
python manage.py importar_series_museu --settings=config.settings.dev
```

Numa série que já existe (incluindo o rascunho `mock-<slug>` que é renomeado),
o estado escolhido no admin é preservado: a reimportação não publica nem
despublica. Para publicar também as que já existiam (só as que têm fontes):

```sh
python manage.py importar_series_museu --settings=config.settings.dev --publicar
```

Uma sala sem fontes fica sempre como rascunho. O comando `importar_grafo`
(uma série de cada vez) não publica e preserva o estado existente. O importador
em lote não corre automaticamente na inicialização. Não há migration nova.
