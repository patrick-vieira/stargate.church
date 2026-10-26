# stargate.church
Portal de notícias sobre tecnologia com uma visão positiva do futuro, da IA e dos seus avanços.

## Como subir no Portainer
1. A imagem é feita a partir do `Dockerfile.prod` e enviada ao Harbor (`harbor.patrick.bet/ak-system/stargate:<tag>`; o push da máquina de build usa `192.168.1.3`).
2. No Portainer: Stacks → Add stack → cola o `docker-compose.portainer.yml`.
3. Variáveis da stack (nunca no ficheiro): `TAG`, `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `POSTGRES_PASSWORD`; opcionais `POSTGRES_DB`, `POSTGRES_USER`, `STARGATE_PORT` (por defeito 8420).
4. Deploy: o `migrate` corre primeiro e termina; só depois arranca o `web`. Os dados do Postgres ficam no volume `pgdata`.
