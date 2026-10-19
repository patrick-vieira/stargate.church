# stargate.church
Portal de notícias sobre tecnologia com uma visão positiva do futuro, da IA e dos seus avanços.

## Como subir no Portainer
1. A imagem que o Portainer puxa é `harbor.patrick.bet/ak-system/stargate:<TAG>`, construída (`Dockerfile.prod`) e enviada para o Harbor pelo Hokage. O push a partir da máquina de build continua em `192.168.1.3` (mesmo Harbor, outro nome).
2. No Portainer: *Stacks → Add stack → Web editor*, cola o `docker-compose.portainer.yml`.
3. Variáveis da stack (nunca no ficheiro): `TAG`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS` (ex.: `192.168.1.x`), `POSTGRES_PASSWORD`. Opcionais: `DJANGO_CSRF_TRUSTED_ORIGINS` (ex.: `http://192.168.1.x:8180`), `WEB_PORT` (por defeito 8180), `POSTGRES_DB`, `POSTGRES_USER`.
4. *Deploy the stack*: o `migrate` corre uma vez e o `web` só arranca depois dele.
5. Com HTTPS atrás de proxy, põe `DJANGO_SECURE_SSL_REDIRECT`, `DJANGO_SESSION_COOKIE_SECURE` e `DJANGO_CSRF_COOKIE_SECURE` a `true` (por defeito `false`, para a subida em http na LAN).
