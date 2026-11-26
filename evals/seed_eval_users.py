import os
import sys

# Ensure root directory is on sys.path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

# Configure environment for flashsale_eval
os.environ["DJANGO_SETTINGS_MODULE"] = "flashsale.settings"
os.environ["DB_NAME"] = "flashsale_eval"

import django
django.setup()

from django.conf import settings
import datetime
settings.SIMPLE_JWT = {
    'ACCESS_TOKEN_LIFETIME': datetime.timedelta(days=1),
}

from users.models import User
from rest_framework_simplejwt.tokens import RefreshToken
import json

def seed_users(count=250):
    print(f"Seeding {count} distinct test users in 'flashsale_eval'...")
    user_tokens = []
    
    for i in range(1, count + 1):
        username = f"eval_user_{i}"
        user, created = User.objects.get_or_create(username=username, defaults={"email": f"{username}@example.com"})
        if created:
            user.set_password(os.environ.get("EVAL_USER_PASSWORD", "testpass123"))
            user.save()
        
        token = str(RefreshToken.for_user(user).access_token)
        user_tokens.append({
            "user_id": user.id,
            "username": user.username,
            "token": token
        })
        
    print(f"Successfully seeded {len(user_tokens)} users.")
    with open("evals/eval_users.json", "w") as f:
        json.dump(user_tokens, f)
    print("Saved user tokens to evals/eval_users.json")

if __name__ == "__main__":
    seed_users()
