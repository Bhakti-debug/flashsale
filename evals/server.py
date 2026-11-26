import os
import sys
import datetime

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ["DJANGO_SETTINGS_MODULE"] = "flashsale.settings"
os.environ["DB_NAME"] = "flashsale_eval"

import django
django.setup()

from django.conf import settings
settings.ROOT_URLCONF = "evals.eval_urls"
settings.SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': datetime.timedelta(days=1),
}

from django.core.servers.basehttp import WSGIRequestHandler, ThreadedWSGIServer
from django.core.handlers.wsgi import WSGIHandler

def run_server(port=8008):
    handler = WSGIHandler()
    server_address = ('127.0.0.1', port)
    httpd = ThreadedWSGIServer(server_address, WSGIRequestHandler)
    httpd.set_app(handler)
    print(f"Evaluation ThreadedWSGIServer running on http://127.0.0.1:{port} (PID: {os.getpid()})")
    sys.stdout.flush()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("Server stopped.")
    finally:
        httpd.server_close()

if __name__ == '__main__':
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8008
    run_server(port)
