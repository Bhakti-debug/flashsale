import os
import sys
import time
import json
import requests
import datetime
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

# Ensure root directory is on sys.path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

os.environ["DJANGO_SETTINGS_MODULE"] = "flashsale.settings"
os.environ["DB_NAME"] = "flashsale_eval"

import django
django.setup()

from django.utils import timezone
from sales.models import Product, FlashSale, Order
from django.db import connection

SERVER_URL = "http://127.0.0.1:8008"

def load_user_tokens():
    with open("evals/eval_users.json", "r") as f:
        return json.load(f)

def create_test_sale(stock):
    # Ensure a product exists
    product, _ = Product.objects.get_or_create(
        name="Eval Benchmark Phone",
        defaults={"original_price": 1000.00}
    )
    now = timezone.now()
    sale = FlashSale.objects.create(
        product=product,
        sale_price=500.00,
        total_stock=stock,
        remaining_stock=stock,
        start_time=now - datetime.timedelta(minutes=5),
        end_time=now + datetime.timedelta(hours=2),
        is_active=True
    )
    return sale

def cleanup_sale(sale_id):
    Order.objects.filter(flash_sale_id=sale_id).delete()
    FlashSale.objects.filter(id=sale_id).delete()

def send_purchase_request(url, token, barrier):
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    # Wait for all threads to be ready so they hit the server at the exact same moment
    barrier.wait()
    t0 = time.perf_counter()
    try:
        resp = requests.post(url, headers=headers, timeout=10)
        latency_ms = (time.perf_counter() - t0) * 1000
        return {
            "status_code": resp.status_code,
            "data": resp.json() if resp.status_code < 500 else resp.text,
            "latency_ms": latency_ms,
            "connection_error": False,
            "error_msg": None
        }
    except requests.exceptions.RequestException as e:
        latency_ms = (time.perf_counter() - t0) * 1000
        return {
            "status_code": 0,
            "data": None,
            "latency_ms": latency_ms,
            "connection_error": True,
            "error_msg": str(e)
        }

def run_single_experiment(sale_id, endpoint_path, users_subset):
    concurrency = len(users_subset)
    url = f"{SERVER_URL}{endpoint_path}"
    barrier = Barrier(concurrency)

    with ThreadPoolExecutor(max_workers=concurrency) as executor:
        futures = [
            executor.submit(send_purchase_request, url, u["token"], barrier)
            for u in users_subset
        ]
        results = [f.result() for f in futures]

    return results

def evaluate_run(sale_id, initial_stock, results):
    # Re-fetch from DB
    connection.close() # ensure fresh query
    sale = FlashSale.objects.get(id=sale_id)
    db_orders_count = Order.objects.filter(flash_sale=sale, status='confirmed').count()
    final_stock = sale.remaining_stock

    http_201 = sum(1 for r in results if r["status_code"] == 201)
    http_400 = sum(1 for r in results if r["status_code"] == 400)
    http_401 = sum(1 for r in results if r["status_code"] == 401)
    http_429 = sum(1 for r in results if r["status_code"] == 429)
    http_500 = sum(1 for r in results if r["status_code"] == 500)
    conn_errors = sum(1 for r in results if r["connection_error"])

    oversold_count = max(0, db_orders_count - initial_stock)
    is_stock_negative = final_stock < 0

    return {
        "initial_stock": initial_stock,
        "concurrency": len(results),
        "successful_orders_http": http_201,
        "db_orders_created": db_orders_count,
        "rejected_requests_http": http_400,
        "unauthorized_http_401": http_401,
        "throttled_http_429": http_429,
        "server_error_http_500": http_500,
        "connection_errors": conn_errors,
        "final_stock_db": final_stock,
        "oversold_count": oversold_count,
        "stock_went_negative": is_stock_negative
    }

def run_experiment_suite(experiment_name, endpoint_template, is_naive=False):
    users = load_user_tokens()
    all_runs = []
    
    # Base matrix: stock in [10, 50], concurrency in [50, 200], 3 repetitions
    # Added concurrency 100 (1 run) to profile exact PostgreSQL max_connections ceiling
    matrix = [
        {"stock": 10, "concurrency": 50, "reps": 3},
        {"stock": 10, "concurrency": 100, "reps": 1},
        {"stock": 10, "concurrency": 200, "reps": 3},
        {"stock": 50, "concurrency": 50, "reps": 3},
        {"stock": 50, "concurrency": 100, "reps": 1},
        {"stock": 50, "concurrency": 200, "reps": 3},
    ]

    print(f"\n=======================================================")
    print(f"STARTING {experiment_name.upper()} (Naive={is_naive})")
    print(f"=======================================================")

    for config in matrix:
        stock = config["stock"]
        concurrency = config["concurrency"]
        num_reps = config["reps"] if not is_naive or config["concurrency"] != 100 else 0
        if num_reps == 0:
            continue
        users_subset = users[:concurrency]

        for rep in range(1, num_reps + 1):
            # 1. Create fresh test sale
            sale = create_test_sale(stock)
            endpoint = endpoint_template.format(sale_id=sale.id)

            print(f"[{experiment_name}] Stock={stock}, Concurrency={concurrency}, Rep {rep}/{num_reps} ... ", end="", flush=True)

            # 2. Fire concurrent requests
            raw_results = run_single_experiment(sale.id, endpoint, users_subset)

            # 3. Evaluate results from DB
            summary = evaluate_run(sale.id, stock, raw_results)
            summary["repetition"] = rep
            summary["endpoint"] = endpoint
            summary["is_naive"] = is_naive
            all_runs.append(summary)

            print(f"Done. Orders: {summary['db_orders_created']}, Final Stock: {summary['final_stock_db']}, Oversold: {summary['oversold_count']}, ConnErrors: {summary['connection_errors']}")

            # 4. Clean up after run
            cleanup_sale(sale.id)
            time.sleep(0.5)

    return all_runs

def run_edge_cases():
    users = load_user_tokens()
    edge_results = {}
    print(f"\n=======================================================")
    print(f"STARTING EDGE CASES EVALUATION")
    print(f"=======================================================")

    # Edge Case 1: Same user repeat purchase (20 rapid concurrent requests from SAME user)
    single_user = users[0]
    stock = 10
    sale = create_test_sale(stock)
    endpoint = f"/api/sales/{sale.id}/purchase/"
    same_user_requests = [single_user for _ in range(20)]

    print("[Edge Case 1] Same user 20 rapid concurrent purchase requests ... ", end="", flush=True)
    raw_results = run_single_experiment(sale.id, endpoint, same_user_requests)
    summary_edge1 = evaluate_run(sale.id, stock, raw_results)
    cleanup_sale(sale.id)
    edge_results["same_user_repeat_purchase"] = {
        "concurrency": 20,
        "user_id": single_user["user_id"],
        "summary": summary_edge1
    }
    print(f"Done. Orders: {summary_edge1['db_orders_created']}, Rejected (400): {summary_edge1['rejected_requests_http']}")

    # Edge Case 2: Purchase at zero stock (20 concurrent requests against stock=0)
    sale_zero = create_test_sale(stock=0)
    endpoint_zero = f"/api/sales/{sale_zero.id}/purchase/"
    distinct_20 = users[:20]

    print("[Edge Case 2] 20 concurrent purchase requests against stock=0 ... ", end="", flush=True)
    raw_results_zero = run_single_experiment(sale_zero.id, endpoint_zero, distinct_20)
    summary_edge2 = evaluate_run(sale_zero.id, 0, raw_results_zero)
    cleanup_sale(sale_zero.id)
    edge_results["purchase_at_zero_stock"] = {
        "concurrency": 20,
        "initial_stock": 0,
        "summary": summary_edge2
    }
    print(f"Done. Orders: {summary_edge2['db_orders_created']}, Rejected (400): {summary_edge2['rejected_requests_http']}")

    return edge_results

def main():
    os.makedirs("evals/results", exist_ok=True)

    # Exp 1: Real code (/api/sales/<id>/purchase/)
    exp1_runs = run_experiment_suite(
        experiment_name="experiment1_real",
        endpoint_template="/api/sales/{sale_id}/purchase/",
        is_naive=False
    )
    with open("evals/results/experiment1_real.json", "w") as f:
        json.dump(exp1_runs, f, indent=2)
    print("Saved evals/results/experiment1_real.json")

    # Exp 2: Naive baseline (/evals/sales/<id>/naive-purchase/)
    exp2_runs = run_experiment_suite(
        experiment_name="experiment2_naive",
        endpoint_template="/evals/sales/{sale_id}/naive-purchase/",
        is_naive=True
    )
    with open("evals/results/experiment2_naive.json", "w") as f:
        json.dump(exp2_runs, f, indent=2)
    print("Saved evals/results/experiment2_naive.json")

    # Edge cases
    edge_cases = run_edge_cases()
    with open("evals/results/edge_cases.json", "w") as f:
        json.dump(edge_cases, f, indent=2)
    print("Saved evals/results/edge_cases.json")

    print("\nALL EVALUATION RUNS COMPLETED SUCCESSFULLY.")

if __name__ == "__main__":
    main()
