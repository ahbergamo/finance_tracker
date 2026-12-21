# Raspberry Pi with an external database

Runs FRacker on a Pi while the data stays in MySQL/MariaDB on another machine, such as a NAS.
For a self-contained setup that includes its own database, use `docker_portable/` instead.

## First time

1. Back up the database if it already holds data.
2. On the Pi, create `~/finance_tracker/.env` from `env.example` and run `chmod 600 ~/finance_tracker/.env`.
3. From the repository root on your computer: `docker_pi/deploy.sh user@pi-address`
4. Open `http://pi-address:1310` and create your accounts.
5. Turn off sign-up: set `REGISTRATION_ENABLED=false` in the Pi's `.env` and deploy again.

## Updating

Run `docker_pi/deploy.sh user@pi-address` again. Database migrations run when the app starts, so back up first.

## Troubleshooting

Run these from `~/finance_tracker` on the Pi:

```bash
docker compose -f docker_pi/docker-compose.yml ps
docker compose -f docker_pi/docker-compose.yml logs -f finance_tracker
```

Each request in the log ends with how long the app took to answer it, such as `85ms`. If pages feel slow
but these numbers are small, the delay is between the browser and the Pi rather than in the app or database.

This setup serves plain HTTP and is meant for a home network only. Do not expose port 1310 to the internet.
