"""Interactive local-only PostgreSQL + Django launcher. No passwords saved."""
import getpass,os,subprocess,sys
from pathlib import Path
import psycopg
from psycopg import sql
from upgrade_backup import backup_before_upgrade
ROOT=Path(__file__).resolve().parent
HOST='127.0.0.1'; DB='nexora_erp'; ROLE='nexora_app'
def main():
    print('\nNEXORA ERP — Django / PostgreSQL / OR-Tools (local training only)')
    port=input('PostgreSQL port [5432]: ').strip() or '5432'
    if not port.isdigit() or not 1<=int(port)<=65535:raise ValueError('Invalid port.')
    password=getpass.getpass('NEXORA database role password (choose 12+ characters on first run): ')
    if len(password)<12:raise ValueError('Use at least 12 characters for the NEXORA database role.')
    params=dict(host=HOST,port=port,dbname=DB,user=ROLE,password=password,connect_timeout=5)
    try:
        with psycopg.connect(**params) as conn:
            conn.execute('SELECT 1')
        print('Connected to existing NEXORA ERP database.')
    except psycopg.OperationalError:
        print('Cannot connect to the NEXORA database. If this is your FIRST run, create it now. If you already set it up, check the password and PostgreSQL service instead.')
        if input('Create the dedicated local training database and role if missing? [y/N]: ').strip().lower()!='y':return 1
        admin_password=getpass.getpass('Password for PostgreSQL installer account postgres: ')
        with psycopg.connect(host=HOST,port=port,dbname='postgres',user='postgres',password=admin_password,connect_timeout=5,autocommit=True) as conn:
            if not conn.execute('SELECT 1 FROM pg_roles WHERE rolname=%s',(ROLE,)).fetchone():
                conn.execute(sql.SQL('CREATE ROLE {} LOGIN NOSUPERUSER NOCREATEROLE NOCREATEDB PASSWORD {}').format(sql.Identifier(ROLE),sql.Literal(password)))
                print('Created dedicated restricted login.')
            else:
                print('Role exists; its existing password will not be changed.')
            owner=conn.execute('SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname=%s',(DB,)).fetchone()
            if not owner:
                conn.execute(sql.SQL('CREATE DATABASE {} OWNER {}').format(sql.Identifier(DB),sql.Identifier(ROLE)))
                print('Created dedicated NEXORA training database.')
            elif owner[0]!=ROLE:raise ValueError('Existing database is owned by another role. Refusing to change it.')
        with psycopg.connect(**params) as conn:conn.execute('SELECT 1')
    # Validate ownership/role attributes also when connecting to an existing DB.
    with psycopg.connect(**params) as conn:
        attrs=conn.execute('SELECT rolsuper,rolcreaterole,rolcreatedb FROM pg_roles WHERE rolname=current_user').fetchone()
        owner=conn.execute('SELECT pg_get_userbyid(datdba) FROM pg_database WHERE datname=current_database()').fetchone()
        if any(attrs) or owner[0]!=ROLE:raise ValueError('Use a dedicated unprivileged role that owns the practice database.')
    env={**os.environ,'DJANGO_SETTINGS_MODULE':'config.settings','NEXORA_DEBUG':'1','NEXORA_DB_HOST':HOST,'NEXORA_DB_PORT':port,'NEXORA_DB_NAME':DB,'NEXORA_DB_USER':ROLE,'NEXORA_DB_PASSWORD':password}
    backup_before_upgrade(params)
    for args in [('migrate','--noinput'),('seed_pilot',),('configure_three_shop_pilot',)]:subprocess.run([sys.executable,'manage.py',*args],cwd=ROOT,env=env,check=True)
    print('\nOpen http://127.0.0.1:8020 in Chrome. Keep this terminal open.\n')
    return subprocess.call([sys.executable,'manage.py','runserver','127.0.0.1:8020','--noreload'],cwd=ROOT,env=env)
if __name__=='__main__':
    try:sys.exit(main())
    except KeyboardInterrupt:sys.exit(0)
    except (OSError,ValueError,psycopg.Error,subprocess.CalledProcessError) as e:
        print('Setup could not complete:',e);sys.exit(1)
