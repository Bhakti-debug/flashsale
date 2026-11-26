from django.contrib.auth.models import AbstractUser
from django.db import models

class User(AbstractUser):
    
    phone_number = models.CharField(
                        max_length=15,
                        blank=True,
                        default=''
                    )
    address      = models.TextField(blank=True, default='')
    is_verified  = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.username} ({self.email})"

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}".strip()