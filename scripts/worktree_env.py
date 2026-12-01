"""Entorno aislado por git worktree para trabajar varias tareas en paralelo.

Cada worktree recibe su propio `backend/.env` (copia del repo principal con otra base), su base de
desarrollo `<base>_wt_<worktree>` clonada de la principal, su base de pruebas (`TEST_DATABASE_NAME`)
y un par de puertos propios (backend 8000+N, frontend 4200+N). Así dos agentes no se pisan
migraciones, datos, `test_<base>` ni puertos.

El script lee y escribe el `.env` para que el agente no tenga que abrirlo: nunca imprime la URL
de la base ni credenciales.

Uso (desde el worktree, vía el wrapper que elige el Python del repo principal):
    bash scripts/worktree.sh setup [--empty] [--no-migrate]
    bash scripts/worktree.sh status [--all]
    bash scripts/worktree.sh teardown [--yes]
"""
import argparse
import contextlib
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

MARKER = '# --- worktree: generado por scripts/worktree_env.py (no editar a mano) ---'
WT_KEYS = ('TEST_DATABASE_NAME', 'WORKTREE_SLOT', 'WORKTREE_BACKEND_PORT', 'WORKTREE_FRONTEND_PORT')
BACKEND_BASE = 8000
FRONTEND_BASE = 4200
MAX_SLOTS = 99
PG_MAX_NAME = 63
LOCK_NAME = 'worktree-env-setup.lock'
LOCK_STALE_SECONDS = 30
LOCK_TIMEOUT_SECONDS = 10


# ---------------------------------------------------------------- git / rutas

def git(*args, cwd):
    return subprocess.check_output(['git', *args], cwd=cwd, text=True).strip()


def git_dir(cwd):
    """Directorio `.git` común a todos los worktrees (para el lock de slots)."""
    common = Path(git('rev-parse', '--git-common-dir', cwd=cwd))
    if not common.is_absolute():
        common = (Path(cwd) / common)
    return common.resolve()


def repo_roots(cwd):
    """(raíz del worktree actual, raíz del repo principal)."""
    top = Path(git('rev-parse', '--show-toplevel', cwd=cwd)).resolve()
    return top, git_dir(cwd).parent


@contextlib.contextmanager
def setup_lock(cwd):
    """Evita que dos `setup` concurrentes elijan el mismo slot (AC-02)."""
    lock_path = git_dir(cwd) / LOCK_NAME
    deadline = time.monotonic() + LOCK_TIMEOUT_SECONDS
    while True:
        try:
            os.close(os.open(lock_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY))
            break
        except FileExistsError:
            try:
                stale = time.time() - lock_path.stat().st_mtime > LOCK_STALE_SECONDS
            except FileNotFoundError:
                continue
            if stale:
                lock_path.unlink(missing_ok=True)
                continue
            if time.monotonic() >= deadline:
                sys.exit('No pude tomar el lock de setup: otro `setup` está en curso. Reintenta.')
            time.sleep(0.2)
    try:
        yield
    finally:
        lock_path.unlink(missing_ok=True)


def worktree_paths(cwd):
    out = git('worktree', 'list', '--porcelain', cwd=cwd)
    return [Path(line[len('worktree '):]) for line in out.splitlines() if line.startswith('worktree ')]


# ---------------------------------------------------------------- .env

def read_env(path):
    values = {}
    if not path.exists():
        return values
    for raw in path.read_text(encoding='utf-8').splitlines():
        line = raw.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, _, value = line.partition('=')
        key = key.strip()
        if key.startswith('export '):
            key = key[len('export '):].strip()
        values[key] = value.strip().strip('"').strip("'")
    return values


def base_lines(main_env):
    """Líneas del .env principal sin el bloque de worktree ni sus claves."""
    lines = []
    for raw in main_env.read_text(encoding='utf-8').splitlines():
        if raw.strip() == MARKER:
            break
        key = raw.split('=', 1)[0].strip().removeprefix('export ').strip()
        if key in WT_KEYS:
            continue
        lines.append(raw)
    while lines and not lines[-1].strip():
        lines.pop()
    return lines


def write_worktree_env(path, main_env, database_url, test_db, slot):
    out = []
    for raw in base_lines(main_env):
        key = raw.split('=', 1)[0].strip().removeprefix('export ').strip()
        out.append(f'DATABASE_URL={database_url}' if key == 'DATABASE_URL' else raw)
    out += [
        '',
        MARKER,
        f'TEST_DATABASE_NAME={test_db}',
        f'WORKTREE_SLOT={slot}',
        f'WORKTREE_BACKEND_PORT={BACKEND_BASE + slot}',
        f'WORKTREE_FRONTEND_PORT={FRONTEND_BASE + slot}',
        '',
    ]
    path.write_text('\n'.join(out), encoding='utf-8')


# ---------------------------------------------------------------- nombres / puertos

def slugify(name):
    return re.sub(r'[^a-z0-9]+', '_', name.lower()).strip('_') or 'wt'


def db_names(base_db, worktree_name):
    slug = slugify(worktree_name)
    name = f'{base_db}_wt_{slug}'
    limit = PG_MAX_NAME - len('test_')
    if len(name) > limit:
        digest = hashlib.sha1(slug.encode(), usedforsecurity=False).hexdigest()[:8]
        name = f'{name[:limit - 9]}_{digest}'
    return name, f'test_{name}'


def with_db(url, db):
    parts = urlsplit(url)
    return urlunsplit(parts._replace(path=f'/{db}'))


def db_from_url(url):
    return urlsplit(url).path.lstrip('/')


def port_free(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        try:
            sock.bind(('127.0.0.1', port))
        except OSError:
            return False
    return True


def pick_slot(top, cwd):
    current = read_env(top / 'backend' / '.env')
    if current.get('WORKTREE_SLOT', '').isdigit():
        return int(current['WORKTREE_SLOT'])
    taken = set()
    for path in worktree_paths(cwd):
        if path.resolve() == top:
            continue
        slot = read_env(path / 'backend' / '.env').get('WORKTREE_SLOT', '')
        if slot.isdigit():
            taken.add(int(slot))
    for slot in range(1, MAX_SLOTS + 1):
        if slot not in taken and port_free(BACKEND_BASE + slot) and port_free(FRONTEND_BASE + slot):
            return slot
    sys.exit(f'No hay puertos libres entre {BACKEND_BASE + 1} y {BACKEND_BASE + MAX_SLOTS}.')


# ---------------------------------------------------------------- PostgreSQL

def connect_maintenance(url):
    try:
        import psycopg
    except ImportError:
        sys.exit('Falta psycopg: corre el script con el Python de backend/.venv (usa scripts/worktree.sh).')
    return psycopg.connect(with_db(url, 'postgres'), autocommit=True)


def db_exists(conn, name):
    return conn.execute('SELECT 1 FROM pg_database WHERE datname = %s', (name,)).fetchone() is not None


def create_db(conn, name, template):
    from psycopg import errors, sql
    if template:
        try:
            conn.execute(sql.SQL('CREATE DATABASE {} TEMPLATE {}').format(
                sql.Identifier(name), sql.Identifier(template)))
            return f'clonada de {template}'
        except errors.ObjectInUse:
            print(f'  ! {template} tiene conexiones abiertas (¿runserver del repo principal?): '
                  'creo la base vacía y la migro.')
    conn.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)))
    return 'vacía'


def redact(text, *urls):
    """Reemplaza por `***` la URL y, si vienen por separado, host/usuario/contraseña (AC-03)."""
    for url in urls:
        if not url:
            continue
        text = text.replace(url, '***')
        parts = urlsplit(url)
        for secret in (parts.password, parts.username, parts.hostname):
            if secret:
                text = text.replace(secret, '***')
    return text


def drop_db(conn, name):
    from psycopg import errors, sql
    try:
        conn.execute(sql.SQL('DROP DATABASE IF EXISTS {} WITH (FORCE)').format(sql.Identifier(name)))
    except errors.SyntaxError:  # PostgreSQL < 13
        conn.execute(sql.SQL('DROP DATABASE IF EXISTS {}').format(sql.Identifier(name)))


# ---------------------------------------------------------------- comandos

def describe(top, env):
    backend, frontend = env.get('WORKTREE_BACKEND_PORT'), env.get('WORKTREE_FRONTEND_PORT')
    print(f'  worktree:      {top.name}')
    print(f'  base dev:      {db_from_url(env.get("DATABASE_URL", ""))}')
    print(f'  base pruebas:  {env.get("TEST_DATABASE_NAME")}')
    print(f'  backend:       python manage.py runserver 127.0.0.1:{backend}   (desde backend/)')
    print(f'  frontend:      npm start -- --port {frontend} --proxy-config proxy.worktree.json'
          '   (desde frontend/panel_admin/)')
    print(f'  app:           http://localhost:{frontend}')


def warn_exported_env():
    exported = [key for key in ('DATABASE_URL', 'TEST_DATABASE_NAME') if key in os.environ]
    if exported:
        print(f'  ! Variables exportadas en tu shell: {", ".join(exported)}. Tienen prioridad sobre '
              'backend/.env y anularían el aislamiento: quítalas (unset) antes de correr el backend.')


def cmd_setup(args, cwd):
    top, main = repo_roots(cwd)
    if top == main:
        print('Estás en el repo principal: no hace falta (usa 8000/4200 y tu base de siempre).')
        return
    main_env = main / 'backend' / '.env'
    if not main_env.exists():
        sys.exit(f'No existe {main_env}: créalo en el repo principal según CLAUDE.md.')
    main_url = read_env(main_env).get('DATABASE_URL')
    if not main_url:
        sys.exit('El .env principal no define DATABASE_URL.')

    base_db = db_from_url(main_url)
    dev_db, test_db = db_names(base_db, top.name)
    worktree_url = with_db(main_url, dev_db)

    print(f'Preparando worktree {top.name} …')
    with connect_maintenance(main_url) as conn:
        if db_exists(conn, dev_db):
            print(f'  base {dev_db}: ya existía')
        else:
            how = create_db(conn, dev_db, None if args.empty else base_db)
            print(f'  base {dev_db}: creada ({how})')

    with setup_lock(cwd):
        slot = pick_slot(top, cwd)
        write_worktree_env(top / 'backend' / '.env', main_env, worktree_url, test_db, slot)
        proxy = {'/api': {'target': f'http://127.0.0.1:{BACKEND_BASE + slot}', 'secure': False}}
        frontend_dir = top / 'frontend' / 'panel_admin'
        if frontend_dir.is_dir():
            (frontend_dir / 'proxy.worktree.json').write_text(json.dumps(proxy, indent=2) + '\n', encoding='utf-8')

    if not args.no_migrate:
        child_env = {k: v for k, v in os.environ.items() if k not in ('DATABASE_URL', 'TEST_DATABASE_NAME')}
        print('  migrate …')
        result = subprocess.run([sys.executable, 'manage.py', 'migrate', '--noinput'],
                                cwd=top / 'backend', env=child_env, capture_output=True, text=True)
        if result.returncode != 0:
            output = redact(f'{result.stdout[-2000:]}\n{result.stderr[-2000:]}', worktree_url, main_url)
            print(output)
            sys.exit(
                '  migrate falló (ver arriba, salida saneada). El .env y la base quedaron creados; '
                'corrige y repite.'
            )
        print('  migrate OK')

    warn_exported_env()
    print('Listo:')
    describe(top, read_env(top / 'backend' / '.env'))


def cmd_status(args, cwd):
    top, _ = repo_roots(cwd)
    paths = worktree_paths(cwd) if args.all else [top]
    found = False
    for path in paths:
        env = read_env(path / 'backend' / '.env')
        if not env.get('WORKTREE_SLOT'):
            if not args.all:
                print('Este worktree no está preparado: corre `bash scripts/worktree.sh setup`.')
            continue
        found = True
        describe(path, env)
        print()
    if args.all and not found:
        print('Ningún worktree preparado todavía.')


def cmd_teardown(args, cwd):
    top, main = repo_roots(cwd)
    if top == main:
        sys.exit('Estás en el repo principal: teardown solo aplica a worktrees.')
    env = read_env(top / 'backend' / '.env')
    main_url = read_env(main / 'backend' / '.env').get('DATABASE_URL')
    if not env.get('WORKTREE_SLOT') or not main_url:
        sys.exit('Este worktree no fue preparado con setup (o falta el .env principal): no borro nada.')
    dev_db, test_db = db_from_url(env['DATABASE_URL']), env.get('TEST_DATABASE_NAME', '')
    base_db = db_from_url(main_url)
    targets = [name for name in (dev_db, test_db) if name and '_wt_' in name and name != base_db]
    if not targets:
        sys.exit('No encontré bases de worktree que borrar.')
    print('Se borrarán (sin vuelta atrás): ' + ', '.join(targets))
    if not args.yes:
        try:
            answer = input('¿Continuar? [s/N] ').strip().lower()
        except EOFError:
            print('Cancelado.')
            return
        if answer not in ('s', 'si', 'sí', 'y', 'yes'):
            print('Cancelado.')
            return
    with connect_maintenance(main_url) as conn:
        for name in targets:
            drop_db(conn, name)
            print(f'  borrada {name}')
    print(f'Ahora puedes quitar el worktree: git worktree remove "{top}"')


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='replace')
    parser = argparse.ArgumentParser(description='Entorno aislado (base, pruebas, puertos) por git worktree.')
    sub = parser.add_subparsers(dest='command', required=True)
    setup = sub.add_parser('setup', help='crea .env, base, puertos y migra (idempotente)')
    setup.add_argument('--empty', action='store_true', help='base vacía en vez de clonar la principal')
    setup.add_argument('--no-migrate', action='store_true', help='no correr migrate')
    status = sub.add_parser('status', help='muestra base y puertos de este worktree')
    status.add_argument('--all', action='store_true', help='todos los worktrees preparados')
    teardown = sub.add_parser('teardown', help='borra las bases de este worktree')
    teardown.add_argument('--yes', action='store_true', help='no pedir confirmación')
    args = parser.parse_args(argv)
    cwd = os.getcwd()
    {'setup': cmd_setup, 'status': cmd_status, 'teardown': cmd_teardown}[args.command](args, cwd)


if __name__ == '__main__':
    main()
