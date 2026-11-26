from locust import HttpUser, task, between
import random

class FlashSaleUser(HttpUser):
    wait_time = between(0.1, 0.5)
    token = None
    user_id = None
    sale_ids = []

    def on_start(self):
        self.user_id = random.randint(1, 1000)

        response = self.client.post(
            "/api/auth/login/",
            json={
                "username": f"testuser{self.user_id}",
                "password": "testpass123"
            }
        )
        if response.status_code == 200:
            self.token = response.json()['access']

        # Fetch real active sale IDs so we never hit a 404
        sales_response = self.client.get("/api/sales/")
        if sales_response.status_code == 200:
            sales = sales_response.json()
            self.sale_ids = [s['id'] for s in sales]

    @task(1)
    def view_sales(self):
        self.client.get("/api/sales/")

    @task(3)
    def purchase_item(self):
        if not self.token or not self.sale_ids:
            return

        sale_id = random.choice(self.sale_ids)

        self.client.post(
            f"/api/sales/{sale_id}/purchase/",
            headers={
                "Authorization": f"Bearer {self.token}"
            },
            name="/api/sales/[id]/purchase/"
        )