import requests
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

def check_conn(url, concurrency=200):
    barrier = Barrier(concurrency)
    def fetch(_):
        barrier.wait()
        try:
            r = requests.get(url, timeout=5)
            return ("STATUS", r.status_code)
        except Exception as e:
            return ("ERROR", type(e).__name__, str(e))

    with ThreadPoolExecutor(max_workers=concurrency) as ex:
        results = list(ex.map(fetch, range(concurrency)))

    statuses = [r for r in results if r[0] == "STATUS"]
    errors = [r for r in results if r[0] == "ERROR"]
    print(f"Concurrency: {concurrency} -> Successful HTTP responses: {len(statuses)}, Connection Errors: {len(errors)}")
    if errors:
        sample_types = {}
        for err in errors:
            sample_types[err[1]] = err[2]
        print("Error breakdown:")
        for t, msg in sample_types.items():
            print(f"  [{t}]: {msg[:120]}")

if __name__ == "__main__":
    check_conn("http://127.0.0.1:8008/api/sales/", concurrency=200)
