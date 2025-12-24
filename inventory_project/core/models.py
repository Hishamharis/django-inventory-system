from django.db import models
from django.contrib.auth.models import User

class Product(models.Model):
    name = models.CharField(max_length=100)
    quantity = models.IntegerField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    
    # NEW: Optional notes field for Batch #, Expiry, or Description
    description = models.TextField(blank=True, null=True, default="")

    @property
    def total_value(self):
        return self.quantity * self.price
        
    def __str__(self):
        return self.name

# --- AUDIT LOG TABLE ---
class AuditLog(models.Model):
    action = models.CharField(max_length=50)   # e.g., "CREATED", "DELETED"
    details = models.CharField(max_length=300) # e.g., "Added 5 Apples"
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.action} - {self.user}"