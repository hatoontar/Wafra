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
