# Production Docker deployment

> Para el deploy automático en cada merge a `main`, ver [github-actions.md](github-actions.md). Esta guía describe el procedimiento manual equivalente.

This stack builds two images: Django/Gunicorn and Angular production/Nginx. Existing nginx-proxy terminates HTTPS and routes both www.pocketbiz.website and app.pocketbiz.website to frontend port 80. Frontend serves the SPA, forwards /api and /admin to backend, and serves collected Django static files. No host ports, database service or replacement public proxy are created.

## Host prerequisites

Use Docker Engine with the Compose v2 plugin on the droplet. Check DNS A records for both domains point at the droplet (and any AAAA record reaches it), ports 80/443 reach the existing proxy, and the proxy/acme volumes/socket configuration already works.

Discover the existing PostgreSQL network, without exposing credentials:

```sh
docker inspect db_v2 --format '{{range $name, $_ := .NetworkSettings.Networks}}{{$name}} {{end}}'
docker network inspect proxy --format '{{.Name}}'
```

Choose an existing network on db_v2 which resolves db_v2. Keep it and proxy restricted to trusted containers: production Django trusts X-Forwarded-Proto. Backend joins the database network and project app network; frontend joins app and proxy.

## Runtime configuration

Export these in the deployment shell through your normal secret management. Do not put actual secrets in the repository or Docker build arguments:

```sh
export DATABASE_NETWORK='replace-with-existing-db-network'
export DATABASE_URL='postgresql://USER:URL_ENCODED_PASSWORD@db_v2:5432/APP_DATABASE'
export SECRET_KEY='replace-with-a-long-random-production-secret'
export IMAGE_TAG='replace-with-immutable-release-tag'
# Optional: TIME_ZONE (default America/La_Paz), REGISTRATION_ENABLED (default True)
```

The application database/user must already exist; use a dedicated least-privilege database role. URL-encode reserved characters in credentials. No secrets are baked into either image. Compose requires all three DATABASE_NETWORK, DATABASE_URL and SECRET_KEY. ALLOWED_HOSTS and proxy/certificate domains are fixed to the requested two domains. Django DEBUG stays False.

VIRTUAL_HOST and LETSENCRYPT_HOST are www.pocketbiz.website,app.pocketbiz.website (comma separated without spaces); LETSENCRYPT_EMAIL is joe.doe@pocketbiz.com. Change this address in compose.yaml before rollout if it is only an example address.

## Build and first deployment

From the repository root:

```sh
# Validate without printing rendered environment/credentials.
docker compose config --quiet
docker compose build --pull
# Back up the application database with your existing host backup procedure first.
docker compose run --rm --no-deps backend python manage.py migrate --noinput
docker compose up -d --wait
docker compose ps
docker compose logs --tail=100 backend import-worker frontend
```

Build installs the declared Python/npm packages inside build stages. Backend starts as UID 10001, collects static files into a named volume, then runs two Gunicorn workers. Frontend starts after backend liveness is healthy and mounts the volume read-only. The health API checks process availability, not database readiness. Migrations run only when explicitly requested above. Do not run migrations against an unrelated application's database.

### Importaciones en segundo plano

`import-worker` usa la misma imagen que `backend` y ejecuta `python manage.py run_import_worker`: toma las importaciones de ventas en cola (estado `QUEUED`) y las carga venta a venta, con la empresa y el usuario guardados en cada corrida. Sin puertos ni volumen de estáticos; `docker compose up -d --wait` lo levanta junto al resto. Si no está en marcha, las importaciones quedan «En cola» sin avanzar.

```sh
docker compose ps import-worker
docker compose logs --tail=100 import-worker
# Procesar la cola a mano (por ejemplo, con el worker detenido):
docker compose run --rm --no-deps import-worker python manage.py run_import_worker --once
```

Una importación `RUNNING` sin latido durante 15 minutos (p. ej. el contenedor se reinició a mitad) pasa a «Con fallos» («se interrumpió»); se reintenta desde la pantalla y lo ya cargado no se duplica. Para desplegar sin cortar una carga, el contenedor espera hasta 2 minutos a terminar la venta en curso al detenerse.

### Documentos clínicos (archivos privados)

Las radiografías y documentos de Odontología (JPG, PNG, PDF; máx. 10 MB) se guardan en el volumen `clinical-files`, montado solo en `backend` en `/app/var/clinical-files` (`CLINICAL_FILES_ROOT`). nginx no lo sirve: la descarga pasa siempre por la API con permiso clínico. La app solo agrega archivos (nunca los sobrescribe ni los borra), así que revertir la imagen no los afecta.

**Antes del primer uso en producción:**

1. Subir el límite de cuerpo del `nginx-proxy` externo para cada host de `VIRTUAL_HOST` (por defecto 1 MB; sin esto, una subida mayor responde 413). En el directorio `vhost.d` montado en `nginx-proxy`:

   ```sh
   echo 'client_max_body_size 12m;' > <vhost.d>/app.pocketbiz.website
   docker exec <nginx-proxy> nginx -s reload
   ```

   El nginx del frontend ya fija `client_max_body_size 12m` para `/api`.

2. **Respaldo del volumen:** el backup del deploy (`pg_dump`) cubre los metadatos, no los archivos. Incluir el volumen en el respaldo del servidor, por ejemplo:

   ```sh
   docker run --rm -v pocketbiz_clinical-files:/data:ro -v "$PWD/backups:/b" alpine tar czf "/b/clinical-files-$(date +%Y%m%d).tgz" -C /data .
   ```

   Restaurar: extraer el `.tgz` en el volumen con `backend` detenido (dueño uid 10001).

If an admin account is needed:

```sh
docker compose exec backend python manage.py createsuperuser
```

A superuser still needs a company assignment for business API access (see CLAUDE.md). Regular registration creates a company through the existing flow.

## Smoke checks

Run after certificates have been issued:

```sh
curl --fail https://www.pocketbiz.website/api/health/
curl --fail https://app.pocketbiz.website/api/health/
curl --fail -I https://app.pocketbiz.website/pocketbiz/login
curl --fail -I https://app.pocketbiz.website/admin/login/
curl --fail -I https://app.pocketbiz.website/static/admin/css/base.css
# Expect 404, never the SPA HTML:
curl -I https://app.pocketbiz.website/assets/does-not-exist.js
curl -I https://app.pocketbiz.website/api/does-not-exist/
```

Confirm health JSON, both certificate hostnames, deep-route refresh, admin styling and successful admin login/CSRF. API errors must remain Django responses. Browser-check a normal login and one read against the existing database. If HTTPS loops, verify the outer proxy overwrites forwarded protocol and frontend preserves it; keep SECURE_SSL_REDIRECT enabled.

## Updates and rollback

Keep old image tags available. Back up PostgreSQL before explicit migrations. Build a new immutable IMAGE_TAG, run migration only if needed, then compose up. Nginx uses Docker DNS dynamically; restart frontend after backend replacement if troubleshooting stale connections.

To revert application images, export the previous IMAGE_TAG then run:

```sh
docker compose up -d --no-build --wait
```

This task adds no migrations. Future schema changes need their own backwards-compatibility or restore plan; image rollback alone does not undo migrations. Never use docker compose down -v: that would delete collected static data. External PostgreSQL/proxy resources are not owned by this stack. No command here stops the existing db_v2 or proxy containers.

## Verification limits

Compose interpolation can be validated without a daemon. Image builds, Nginx syntax checks and runtime routing/health checks require Docker running. Complete those checks before approving or deploying this change.
### Build memory on small droplets

The Angular build defaults to one worker and a 1536 MiB V8 old-space heap, matching the low-memory deployment configuration:

```dockerfile
RUN NG_BUILD_MAX_WORKERS="$NG_BUILD_MAX_WORKERS" NODE_OPTIONS="$NODE_OPTIONS" \
    npm run build -- --configuration production
```

These defaults are Docker build ARGs and apply only to production compilation. They are not Nginx runtime environment variables. The heap cap is not total process memory and does not allocate more physical RAM. A 1 GiB droplet with 2 GiB swap may build slowly and can still run out of memory alongside existing services.

Build services sequentially to avoid overlapping build workloads:

```sh
docker compose build backend
docker compose build frontend
```

The default is equivalent to the user's suggested NG_BUILD_MAX_WORKERS=1 NODE_OPTIONS=--max-old-space-size=1536. For a larger build host, override explicitly:

```sh
docker compose build \
  --build-arg NG_BUILD_MAX_WORKERS=1 \
  --build-arg NODE_OPTIONS="--max-old-space-size=3072" \
  frontend
```

Do not use a larger heap on the 1 GiB droplet without sufficient available RAM/swap. Shell exports alone are not forwarded automatically into Docker build steps; use --build-arg. If the default still fails, build on a larger compatible Linux builder/CI runner and transfer both tagged images to the droplet, rather than repeatedly increasing the heap. Exit 137 or an OS-killed process points to a total-memory limit, which differs from V8's JS heap error. Sass deprecation warnings are not the cause of the heap failure.

Reference: [Node heap sizing](https://nodejs.org/api/cli.html#--max-old-space-sizesize-in-mib).
