"""Pre-upgrade logical backup; no credentials stored in archive filenames or logs."""
from datetime import datetime
from pathlib import Path
import os,shutil,subprocess
import psycopg

def migration_pending(params):
    with psycopg.connect(**params) as conn:
        if not conn.execute("SELECT to_regclass('django_migrations')").fetchone()[0]:
            return False
        applied={row[0] for row in conn.execute("SELECT name FROM django_migrations WHERE app='operations'")}
        if '0001_initial' not in applied:return False
        if '0004_three_shop_pilot' not in applied:return True
        row=conn.execute('SELECT seeded,three_shop_seeded FROM operations_pilotcontrol WHERE id=1').fetchone()
        return bool(row and row[0] and not row[1])

def pg_tool(name):
    suffix='.exe' if os.name=='nt' else ''
    override=os.environ.get('NEXORA_PG_BIN')
    if override:
        p=Path(override)/(name+suffix)
        if p.is_file():return str(p)
        raise ValueError(f'{name} not found in NEXORA_PG_BIN; check the PostgreSQL bin directory.')
    found=shutil.which(name)
    if found:return found
    if os.name=='nt':
        root=Path(os.environ.get('ProgramFiles',r'C:\Program Files'))/'PostgreSQL'
        versions=sorted((p for p in root.glob('*') if (p/'bin'/(name+suffix)).is_file()),key=lambda p:tuple(int(t) if t.isdigit() else 0 for t in p.name.split('.')),reverse=True)
        if versions:return str(versions[0]/'bin'/(name+suffix))
    raise ValueError(f'{name} not found. Set NEXORA_PG_BIN to the PostgreSQL bin folder and try again.')

def backup_before_upgrade(params,folder=None):
    if not migration_pending(params):return None
    dump,restore=pg_tool('pg_dump'),pg_tool('pg_restore')
    folder=Path(folder) if folder else Path.home()/'.nexora_backups'
    folder.mkdir(parents=True,exist_ok=True)
    backup=folder/('nexora_erp_before_three_shop_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')+'.dump')
    if backup.exists():raise ValueError('Backup file already exists. Retry.')
    env={**os.environ,'PGPASSWORD':params['password'],'PGCONNECT_TIMEOUT':'10'}
    print('Creating database backup before migration...',flush=True)
    try:
        subprocess.run([dump,'--format=custom','--no-password','--host',params['host'],'--port',str(params['port']),'--username',params['user'],'--dbname',params['dbname'],'--file',str(backup)],env=env,check=True)
        if not backup.is_file() or backup.stat().st_size==0:raise ValueError('Database backup is empty.')
        subprocess.run([restore,'--list',str(backup)],env=env,stdout=subprocess.DEVNULL,check=True)
    except (OSError,subprocess.CalledProcessError,ValueError) as e:
        if backup.exists():backup.unlink()
        raise ValueError('Backup failed. Migration cancelled; existing database not upgraded.') from e
    print(f'Backup archive created and catalog verified: {backup}',flush=True)
    return backup
