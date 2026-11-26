import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
import os
import subprocess
import sys

def setup():
    # Load .env if present
    env_file = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env')
    if os.path.exists(env_file):
        with open(env_file, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    k, v = line.split('=', 1)
                    os.environ.setdefault(k.strip(), v.strip().strip("'\""))

    db_password = os.environ.get("DB_PASSWORD")
    if not db_password:
        raise RuntimeError("DB_PASSWORD environment variable is not set.")
    db_user = os.environ.get("DB_USER", "postgres")
    db_host = os.environ.get("DB_HOST", "localhost")
    db_port = os.environ.get("DB_PORT", "5432")

    # Connect to default postgres DB
    conn = psycopg2.connect(dbname="postgres", user=db_user, password=db_password, host=db_host, port=db_port)
    conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
    cur = conn.cursor()
    
    cur.execute("SELECT 1 FROM pg_database WHERE datname='flashsale_eval'")
    if not cur.fetchone():
        cur.execute("CREATE DATABASE flashsale_eval")
        print("Database 'flashsale_eval' created.")
    else:
        print("Database 'flashsale_eval' already exists.")
    cur.close()
    conn.close()

    # Run migrations against flashsale_eval
    env = os.environ.copy()
    env["DB_NAME"] = "flashsale_eval"
    print("Applying migrations on 'flashsale_eval'...")
    res = subprocess.run([sys.executable, "manage.py", "migrate"], env=env, capture_output=True, text=True)
    if res.returncode == 0:
        print("Migrations successfully applied to 'flashsale_eval'.")
    else:
        print("Migration failed:\n", res.stderr)

if __name__ == "__main__":
    setup()
