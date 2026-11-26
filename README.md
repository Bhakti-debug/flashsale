# FlashSale Engine

A high-concurrency Django REST backend engineered to manage inventory tracking and eliminate overselling during high-demand flash sale events.

---

## Architecture Overview

* **Backend:** Django 6.0.2 & Django REST Framework (DRF)
* **Database:** PostgreSQL with pessimistic row-level locking (`select_for_update()`), atomic transactions, and conditional inventory updates
* **Cache & Sessions:** Redis (in-memory caching of active sales catalog with sub-millisecond invalidation)
* **Asynchronous Tasks:** Celery with Redis broker for offloading post-purchase tasks (email logging, analytics)
* **Authentication:** JSON Web Tokens (JWT via `djangorestframework-simplejwt`)

---

## Getting Started

### 1. Prerequisites
* Python 3.13+
* PostgreSQL 15+ running on `localhost:5432`
* Redis server running on `localhost:6379`

### 2. Installation
Clone the repository and install dependencies:
```powershell
# Clone repo
git clone https://github.com/Bhakti-debug/flashsale.git
cd flashsale

# Create and activate virtual environment
python -m venv venv
.\venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Environment Configuration
Copy the template and configure your local credentials:
```powershell
cp .env.example .env
```
Ensure `.env` matches your local database:
```ini
SECRET_KEY=your-random-secret-key
DEBUG=True
DB_NAME=flashsale
DB_USER=postgres
DB_PASSWORD=your_postgres_password
DB_HOST=localhost
DB_PORT=5432
REDIS_CACHE_URL=redis://127.0.0.1:6379/0
CELERY_BROKER_URL=redis://127.0.0.1:6379/1
```

### 4. Database Setup & Migrations
```powershell
python manage.py migrate
```

---

## Creating a Seed Flash Sale with Limited Stock

You can create an active flash sale product with limited inventory using the Django shell:

```powershell
python manage.py shell -c "
import datetime
from django.utils import timezone
from sales.models import Product, FlashSale

product = Product.objects.create(name='Pixel 9 Pro Flash Edition', original_price=80000.00)
now = timezone.now()
sale = FlashSale.objects.create(
    product=product,
    sale_price=49999.00,
    total_stock=20,
    remaining_stock=20,
    start_time=now - datetime.timedelta(minutes=5),
    end_time=now + datetime.timedelta(hours=2),
    is_active=True
)
print(f'Created Sale #{sale.id} for {product.name} with {sale.total_stock} units.')
"
```

---

## Running the Application

### Start Django Server
```powershell
python manage.py runserver
```
* Web Storefront: `http://127.0.0.1:8000/`
* API Sales Catalog: `http://127.0.0.1:8000/api/sales/`
* Purchase Endpoint: `POST http://127.0.0.1:8000/api/sales/<sale_id>/purchase/`

---

## Running Tests & Concurrency Benchmarks

### Automated Unit & Throttle Tests
```powershell
python manage.py test sales --verbosity=2
```

### Concurrency & Overselling Benchmarks
The repository includes automated concurrency evaluations comparing row-locked purchases against an unlocked naive baseline under synchronized thread contention:
```powershell
# 1. Setup isolated evaluation database and test accounts
python evals/setup_eval_db.py
python evals/seed_eval_users.py

# 2. Start threaded test server (in a separate terminal)
python evals/server.py 8008

# 3. Run concurrency benchmark suite
python evals/run_benchmarks.py

# 4. View results table
python evals/print_tables.py
```

> **Note on High-Concurrency Load Testing:**  
> In tests with 100+ and 200+ concurrent clients, a significant share of connections encountered socket read timeouts before reaching or completing within the application due to thread queue saturation while earlier transactions held row locks. The reported zero-oversell results apply strictly to the requests that were successfully established and processed by the application.

For detailed benchmark methodology, hardware specs, and full results, see [EVALS.md](EVALS.md).
