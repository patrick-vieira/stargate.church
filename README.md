# stargate.church

Portal de notícias sobre tecnologia com uma visão positiva do futuro, da IA e dos seus avanços.
O projeto é construído em Python 3.13 com o framework Django 5.2 LTS, utilizando PostgreSQL como banco de dados (SQLite em desenvolvimento) e um sistema de templates com design limpo e moderno.

## Estrutura do Repositório

```text
├── config/       # Configurações do Django (settings, urls, etc.)
├── core/         # App principal (home e funcionalidades gerais)
├── leitores/     # App de gerenciamento de leitores
├── noticias/     # App de domínio editorial (artigos, fontes, temas)
├── scripts/      # Scripts utilitários (ex: testar_cadeira.py)
├── static/       # Arquivos estáticos (CSS, fontes, imagens)
├── docs/         # Documentação complementar
├── manage.py     # Script de gerenciamento do Django
└── README.md     # Esta documentação
```

## Arranque Local (Sem Docker)

Para rodar o projeto localmente com o banco SQLite padrão, siga os passos abaixo:

1. **Crie e ative o ambiente virtual:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```
2. **Instale as dependências de desenvolvimento:**
   ```bash
   pip install -r requirements-dev.txt
   ```
3. **Execute as migrações do banco de dados:**
   ```bash
   python manage.py migrate --settings=config.settings.dev
   ```
4. **Carregue os dados de demonstração (fixture):**
   ```bash
   python manage.py loaddata stargate_demo maquina_fria guerra_maquinas escolhas --settings=config.settings.dev
   ```
5. **Inicie o servidor de desenvolvimento:**
   ```bash
   python manage.py runserver --settings=config.settings.dev
   ```

## Arranque Local (Com Docker)

Você pode utilizar o `docker-compose.yml` para rodar a aplicação junto com o banco PostgreSQL.

1. Crie o arquivo `.env` na raiz do projeto contendo pelo menos a senha do banco:
   ```bash
   echo "POSTGRES_PASSWORD=sua-senha-ficticia" > .env
   ```
2. Inicie os serviços em segundo plano:
   ```bash
   docker compose up -d
   ```

## Ambiente de Staging

O ambiente de staging utiliza as configurações de produção (`config.settings.staging`, que estende `prod.py`), mas difere do ambiente local ou de produção estrita por ser configurado para rodar em HTTP na LAN atrás de um proxy. Dessa forma, as variáveis que forçam HTTPS e cookies seguros (`DJANGO_SECURE_SSL_REDIRECT`, `DJANGO_SESSION_COOKIE_SECURE`, `DJANGO_CSRF_COOKIE_SECURE`) são definidas como `False`.

## Subir no Portainer (STAR-8)

A stack é o `docker-compose.portainer.yml`: `db` (postgres 17, volume `pgdata`), `migrate`
(corre `python manage.py migrate --noinput` uma vez, depois de o `db` estar saudável) e `web`
(gunicorn, só arranca depois de o `migrate` acabar com sucesso). Não há `build:` nem código
montado: a imagem vem do Harbor, `harbor.patrick.bet/ak-system/stargate:${TAG}` (o Portainer
puxa por harbor.patrick.bet; `192.168.1.3` serve só para o push do Hokage).

1. No Portainer: *Stacks → Add stack*, colar o `docker-compose.portainer.yml`.
2. Em *Environment variables*, definir (sem elas a stack não sobe):
   - `TAG` — o SHA do commit da main de onde o Hokage fez a imagem;
   - `DJANGO_SECRET_KEY`, `POSTGRES_PASSWORD` (só letras, números, `-` e `_`: entra no `DATABASE_URL`);
   - `DJANGO_ALLOWED_HOSTS` (ex.: `stargate.church`; o primeiro valor é o Host do healthcheck).
3. Opcionais: `STARGATE_PORT` (porta do host, `8420` por defeito, fora das do EasyON),
   `DJANGO_CSRF_TRUSTED_ORIGINS`, `POSTGRES_DB`/`POSTGRES_USER` (`stargate`), e as de
   HTTPS/HSTS da tabela abaixo (os defeitos são os do prod).
4. *Deploy the stack*. O `web` fica *healthy* quando `/saude/` responde 200: o healthcheck
   usa o Python da imagem, pede `http://127.0.0.1:8000/saude/` com o `Host` do
   `DJANGO_ALLOWED_HOSTS` e `X-Forwarded-Proto: https` (o prod recusa o Host `127.0.0.1` e
   redirecciona HTTP para HTTPS; o `ALLOWED_HOSTS` não foi alargado).

Para actualizar: mudar a `TAG` para o novo SHA e *Update the stack* (o `migrate` volta a correr).

### Limpeza diária (cron)

`python manage.py limpar` apaga o que só cresce: sessões expiradas (`clearsessions`), entradas
expiradas da tabela do cache (`stargate_cache`; um cache que não é de base de dados é saltado)
e as contagens do `UsoDiario` com mais de 30 dias (`--dias-uso N`; os 30 dias estão escritos na
página de Privacidade: mudar um é mudar o outro). Não apaga contas, comentários, votos nem
inscrições da newsletter. `--dry-run` só conta. Uma linha por tipo; idempotente.

Correr uma vez por dia. A stack ainda não tem serviço de cron: no host, um `crontab` que entra
no contentor `web` (o nome real vê-se em `docker ps`; o Portainer usa `<stack>-web-1`):

```cron
# 04:15 todos os dias
15 4 * * * docker exec stargate-web-1 python manage.py limpar >> /var/log/stargate-limpar.log 2>&1
```

Ver primeiro o que sairia: `docker exec stargate-web-1 python manage.py limpar --dry-run`.

## Pré-deploy local (STAR-67)

`python scripts/predeploy_star67.py <pasta>` prova que a main sobe limpa num SQLite NOVO
(env falso, `config.settings.prod`, sem servidor nem porta): `migrate`,
`makemigrations --check`, `loaddata`, `check --deploy`, `collectstatic` e o fumo HTTP
(`django.test.Client`, DEBUG=False).

Conteúdo de demonstração (notícias + série «A IA na ficção», episódios 0–8), idempotente
(correr duas vezes não duplica; não apaga nada):

```bash
python manage.py carregar_demo
```

O comando (STAR-84) carrega as fixtures na ordem que funciona: `stargate_demo` (notícias),
depois os posts (`maquina_fria guerra_maquinas ser_humano escolhas leis_robos_livros
quase_presente placar_post ia_afetiva imersivo_hub`) e a série por último
(`serie_ia_na_ficcao`), porque os episódios apontam para os posts.

`check --deploy` deixa só `security.W005` (HSTS subdomínios) e `security.W021` (HSTS preload):
opt-in deliberado (STAR-30/31), aceites.

## Testes e Qualidade

O projeto possui comandos dedicados para assegurar a qualidade do código:

- **Executar os testes (utiliza SQLite em memória):**
  ```bash
  python manage.py test --settings=config.settings.test
  ```
- **Portão do executor (Lint, formatação, migrações e testes):**
  ```bash
  python scripts/testar_cadeira.py
  ```

## Variáveis de Ambiente

As configurações do projeto suportam as seguintes variáveis através do arquivo `.env` ou do ambiente:

| Nome da Variável               | Obrigatória?        | Exemplo Fictício                                |
|--------------------------------|---------------------|-------------------------------------------------|
| `DJANGO_SETTINGS_MODULE`       | Sim (se não passada)| `config.settings.dev`                           |
| `DJANGO_SECRET_KEY`            | Sim (em prod)       | `chave-secreta-ficticia-super-segura`           |
| `DJANGO_ALLOWED_HOSTS`         | Sim (em prod)       | `localhost,127.0.0.1`                           |
| `DATABASE_URL`                 | Não (default SQLite)| `postgres://user:pass@db:5432/stargate`         |
| `POSTGRES_DB`                  | Não (p/ Docker)     | `stargate`                                      |
| `POSTGRES_USER`                | Não (p/ Docker)     | `stargate_user`                                 |
| `POSTGRES_PASSWORD`            | Sim (p/ Docker)     | `senha-ficticia-banco`                          |
| `DJANGO_CSRF_TRUSTED_ORIGINS`  | Não                 | `https://stargate.church`                       |
| `DJANGO_SECURE_SSL_REDIRECT`   | Não                 | `True` (False em staging)                       |
| `DJANGO_SESSION_COOKIE_SECURE` | Não                 | `True` (False em staging)                       |
| `DJANGO_CSRF_COOKIE_SECURE`    | Não                 | `True` (False em staging)                       |
| `STARGATE_TECTO_CONVERSA`      | Não                 | `20`                                            |
| `STARGATE_TECTO_COMENTARIO`    | Não                 | `10`                                            |
| `STARGATE_TECTO_VOTO`          | Não                 | `30`                                            |
| `EASYON_API_URL`               | Não                 | `https://api.exemplo.com/v1`                    |
| `EASYON_API_KEY_FILE`          | Não                 | `/caminho/para/chave-easyon.txt`                |
