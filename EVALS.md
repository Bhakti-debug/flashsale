# Concurrency & Overselling Evaluation Report

This document records the empirical benchmarking methodology, system configuration, raw results, and findings for the FlashSale Engine concurrency control mechanism.

---

## 1. Environment & Hardware Specifications

* **Operating System:** Windows 11 (64-bit)
* **Python Runtime:** Python 3.13.x
* **Web Framework:** Django 6.0.2 with Django REST Framework 3.16.1
* **Database:** PostgreSQL 17 (Driver: `psycopg2-binary 2.9.10`)
  * `max_connections`: **100** (Default PostgreSQL configuration)
  * Isolation Level: Read Committed
* **Server Under Test:** Django `ThreadedWSGIServer` (`socketserver.ThreadingMixIn` + `WSGIServer`)
* **Evaluation Database:** Dedicated isolated database `flashsale_eval` (Development database `flashsale` untouched)
* **Authentication:** Pre-seeded distinct user accounts (`eval_user_1` to `eval_user_250`) with JWT Bearer tokens

---

## 2. Benchmark Methodology

Two endpoints were benchmarked against identical hardware, network loopback, and database conditions:
1. **Production Code (`/api/sales/<id>/purchase/`):**
   * Uses `with transaction.atomic():`, `FlashSale.objects.select_for_update()`, and conditional decrement `filter(id=sale_id, remaining_stock__gt=0).update(remaining_stock=F('remaining_stock') - 1)`.
2. **Naive Baseline Endpoint (`/evals/sales/<id>/naive-purchase/`):**
   * Separate evaluation helper without application code modifications (`evals/naive_view.py`).
   * Standard read-check-write pattern: `sale.remaining_stock = sale.remaining_stock - 1; sale.save()`.

### Synchronization Mechanism
All concurrent threads synchronize on a `threading.Barrier(concurrency)` prior to issuing HTTP POST requests to guarantee maximum contention at the exact same millisecond.

> **Important Note on High-Concurrency Connection Drops:**  
> In the 100-client and 200-client benchmark runs, a significant share of client connections failed with client-side socket read timeouts before reaching or completing within the application. This occurred because threads queued waiting for the single-row database lock, holding open WSGI server worker threads and exhausting the connection backlog. The oversell and inventory correctness metrics reported below apply strictly to the requests that were successfully established and processed by the application.

---

## 3. Measured Results

Raw machine-readable JSON logs are stored in:
* [evals/results/experiment1_real.json](evals/results/experiment1_real.json)
* [evals/results/experiment2_naive.json](evals/results/experiment2_naive.json)
* [evals/results/edge_cases.json](evals/results/edge_cases.json)

### Experiment 1: Production Code (`select_for_update` + `transaction.atomic` + `remaining_stock__gt=0`)
| Initial Stock | Concurrency | Repetition | Orders Created | Rejected (HTTP 400) | Conn Errors (Socket/Queue Timeout) | Final Stock in DB | Oversold Count |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 10 | 50 | 1 | 10 | 40 | 0 | 0 | **0** |
| 10 | 50 | 2 | 10 | 40 | 0 | 0 | **0** |
| 10 | 50 | 3 | 10 | 40 | 0 | 0 | **0** |
| 10 | 100 | 1 | 10 | 77 | 13 | 0 | **0** |
| 10 | 200 | 1 | 10 | 113 | 77 | 0 | **0** |
| 10 | 200 | 2 | 10 | 102 | 88 | 0 | **0** |
| 10 | 200 | 3 | 10 | 126 | 64 | 0 | **0** |
| 50 | 50 | 1 | 50 | 0 | 0 | 0 | **0** |
| 50 | 50 | 2 | 50 | 0 | 0 | 0 | **0** |
| 50 | 50 | 3 | 50 | 0 | 0 | 0 | **0** |
| 50 | 100 | 1 | 50 | 38 | 12 | 0 | **0** |
| 50 | 200 | 1 | 50 | 62 | 88 | 0 | **0** |
| 50 | 200 | 2 | 50 | 55 | 95 | 0 | **0** |
| 50 | 200 | 3 | 50 | 60 | 90 | 0 | **0** |

* **Zero overselling across all 14 runs.**
* Final database inventory consistently reconciled to exactly `0` whenever demand exceeded stock.

---

### Experiment 2: Naive Baseline (Read-Check-Write, No Row Locks)
| Initial Stock | Concurrency | Repetition | Orders Created | Rejected (HTTP 400) | Conn Errors | Final Stock in DB | Oversold Count | Resulting Anomaly |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| 10 | 50 | 1 | 21 | 29 | 0 | 0 | **+11 (+110%)** | **Oversold** |
| 10 | 50 | 2 | 17 | 33 | 0 | 0 | **+7 (+70%)** | **Oversold** |
| 10 | 50 | 3 | 13 | 37 | 0 | 0 | **+3 (+30%)** | **Oversold** |
| 10 | 200 | 1 | 19 | 112 | 69 | 0 | **+9 (+90%)** | **Oversold** |
| 10 | 200 | 2 | 25 | 114 | 61 | 0 | **+15 (+150%)**| **Oversold** |
| 10 | 200 | 3 | 18 | 123 | 59 | 0 | **+8 (+80%)** | **Oversold** |
| 50 | 50 | 1 | 50 | 0 | 0 | **16** | **0** | **Lost Updates (34 lost)** |
| 50 | 50 | 2 | 50 | 0 | 0 | **18** | **0** | **Lost Updates (32 lost)** |
| 50 | 50 | 3 | 50 | 0 | 0 | **21** | **0** | **Lost Updates (29 lost)** |
| 50 | 200 | 1 | 84 | 59 | 57 | 0 | **+34 (+68%)** | **Oversold** |
| 50 | 200 | 2 | 88 | 55 | 57 | 0 | **+38 (+76%)** | **Oversold** |
| 50 | 200 | 3 | 83 | 38 | 79 | 0 | **+33 (+66%)** | **Oversold** |

#### Key Finding on Baseline:
* At stock = 10, the naive implementation consistently oversold by **+30% to +150%** (up to 25 orders created for 10 units).
* At stock = 50 with 50 concurrent requests, all 50 orders were placed, but PostgreSQL ended with **16–21 units remaining** due to concurrent **lost updates** (multiple threads overwriting stock values).
* At stock = 50 with 200 concurrent requests, overselling reached up to **+76%** (88 orders created for 50 units).

---

### Experiment 3: Edge Cases
1. **Same-User Rapid Repeat Purchases (20 concurrent requests from User #1 against Stock=10):**
   * Successful Orders: **1** (HTTP 201)
   * Rejected: **19** (HTTP 400 `"Already purchased"`)
   * Final Stock: **9**
   * Result: **Pass (100% Idempotency)**
2. **Purchase at Zero Stock (20 concurrent requests against Stock=0):**
   * Successful Orders: **0**
   * Rejected: **20** (HTTP 400 `"Sold out"`)
   * Final Stock: **0**
   * Result: **Pass (Zero stock leak)**

---

## 4. How to Rerun These Evaluations

### Prerequisites
1. Local PostgreSQL running with user `postgres` and credentials matching `.env`.
2. Activate your virtual environment and install dependencies:
   ```powershell
   pip install -r requirements.txt
   ```

### Step-by-Step Rerun
1. **Setup the evaluation database & test users:**
   ```powershell
   python evals/setup_eval_db.py
   python evals/seed_eval_users.py
   ```
2. **Launch the ThreadedWSGIServer in a separate terminal:**
   ```powershell
   python evals/server.py 8008
   ```
3. **Execute the benchmark suite:**
   ```powershell
   python evals/run_benchmarks.py
   ```
4. **Print formatted summary tables:**
   ```powershell
   python evals/print_tables.py
   ```
