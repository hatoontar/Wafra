from django.db import models

class Farmer(models.Model):
    name = models.CharField(max_length=50)
    farm_name = models.CharField(max_length=100)
    email = models.EmailField(max_length=100, primary_key=True)
    hash_password = models.CharField(max_length=100)
    phone_num = models.CharField(max_length=15)
    city = models.CharField(max_length=50)
    region = models.CharField(max_length=50)
    address = models.CharField(max_length=50)
    agricultural_reg_no = models.CharField(max_length=20)
    visibility = models.CharField(
        max_length=20,
        choices=[
            ('Public', 'Public'),
            ('Private', 'Private'),
        ],
        default='Public'
    )
    rating = models.DecimalField(
    max_digits=1,
    decimal_places=1,
    null=True,
    default=0.0
)

    class Meta:
        db_table = 'FARMER'

class AgriculturalSales(models.Model):
    """
    One row = quantity sold + price for one product category,
    in one region, in one month.

    Source: 'Volume and prices of agricultural products sold in the Kingdom'
    (Saudi Open Data Portal)
    """

    region = models.CharField(max_length=100)       
    year = models.IntegerField()                    
    month = models.IntegerField()                    
    category = models.CharField(max_length=100)      
    quantity = models.FloatField()                    
    price_sar = models.FloatField()                   

    class Meta:
        # a category can only appear once per region per month
        unique_together = ("region", "year", "month", "category")
        indexes = [
            models.Index(fields=["region", "category", "year", "month"]),
        ]

    def __str__(self):
        return f"{self.region} - {self.category} - {self.year}/{self.month:02d}"       
class Buyer(models.Model):
    organization_name = models.CharField(max_length=100)
    email = models.EmailField(max_length=100, primary_key=True)
    hash_password = models.CharField(max_length=255)
    phone_num = models.CharField(max_length=15)
    city = models.CharField(max_length=50)
    region = models.CharField(max_length=50)
    commercial_reg_no = models.CharField(max_length=20)

    class Meta:
        db_table = 'BUYER'