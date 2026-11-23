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


class CropDemandRequests(models.Model):
    """
    One row = number of requests for one crop, in one year.

    Source: 'Total Number of Requests per Crop Type' (Saudi Open Data Portal)
    Used as an indicator of yearly crop-level demand.
    """

    crop = models.CharField(max_length=100)   # e.g. تمر, طماطم, نخيل
    year = models.IntegerField()               # e.g. 2022
    requests = models.IntegerField()            # number of requests that year

    class Meta:
        unique_together = ("crop", "year")

    def __str__(self):
        return f"{self.crop} - {self.year}: {self.requests}"
    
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

class Produce(models.Model):
    produce_id = models.CharField(max_length=10, primary_key=True)
    produce_name = models.CharField(max_length=100)
    price = models.FloatField(default=0.0)
    quantity = models.IntegerField(default=0)
    availability = models.CharField(
        max_length=20,
        choices=[
            ('Ready', 'Ready'),
            ('Not Ready', 'Not Ready'),
        ]
    )
    category = models.CharField(
        max_length=30,
        choices=[
            ('Vegetables', 'Vegetables'),
            ('Fruits', 'Fruits'),
            ('Dates', 'Dates'),
            ('Leafy Greens', 'Leafy Greens'),
            ('Grains and Legumes', 'Grains and Legumes'),
            ('Fodder', 'Fodder'),
        ]
    )
    farmer_email = models.CharField(max_length=100)
    recommendation_id = models.CharField(max_length=10)

    class Meta:
        db_table = 'PRODUCE'
class OrderRequest(models.Model):
    request_id = models.CharField(max_length=10, primary_key=True)
    quantity = models.IntegerField()
    date_created = models.DateTimeField(auto_now_add=True)
    status = models.CharField(
        max_length=20,
        choices=[
            ('Pending', 'Pending'),
            ('Accepted', 'Accepted'),
            ('Rejected', 'Rejected'),
        ]
    )
    total_price = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )
    buyer_email = models.CharField(max_length=100)
    farmer_email = models.CharField(max_length=100)
    produce_id = models.CharField(max_length=10)

    class Meta:
        db_table = 'ORDERREQUEST'
class Admin(models.Model):
    email = models.EmailField(max_length=100, primary_key=True)
    hash_password = models.CharField(max_length=255)

    class Meta:
        db_table = 'ADMIN'
class SalesAgreement(models.Model):
    date = models.DateTimeField(
        primary_key=True,
        auto_now_add=True
    )
    buyer_email = models.CharField(
        max_length=100
    )
    farmer_email = models.CharField(
        max_length=100
    )
    request_id = models.CharField(
        max_length=10
    )
    agreement_template_id = models.CharField(
        max_length=10
    )

    class Meta:
        db_table = 'SALESAGREEMENT'

class AgreementTemplate(models.Model):
    agreement_template_id = models.CharField(
        max_length=10,
        primary_key=True
    )
    title = models.CharField(max_length=150, default="تعهد شراء منتجات زراعية")
    terms_buyer = models.TextField()
    terms_farmer = models.TextField()
    cancellation_policy = models.TextField()
    legal_terms = models.TextField()

    class Meta:
        db_table = 'AGREEMENTTEMPLATE'


class Rating(models.Model):
    rating_id = models.CharField(
        max_length=10,
        primary_key=True
    )
    score = models.DecimalField(
        max_digits=1,
        decimal_places=1,
        default=0.0
    )
    buyer_email = models.CharField(max_length=100)
    farmer_email = models.CharField(max_length=100)

    class Meta:
        db_table = 'RATING'
class CropCare(models.Model):
    crop_name = models.CharField(
        max_length=100,
        primary_key=True
    )
    instructions = models.CharField()
    admin_email = models.CharField(max_length=100)
    produce_id = models.CharField(max_length=10)

    class Meta:
        db_table = 'CROPCARE'


class Weather(models.Model):
    weather_id = models.CharField(
        max_length=10,
        primary_key=True
    )
    temperature_avg = models.FloatField()
    temperature_min = models.FloatField()
    temperature_max = models.FloatField()
    precipitation_mm = models.FloatField()
    humidity_avg = models.FloatField()
    wind_speed_kmh = models.FloatField()
    sunlight_hours = models.FloatField()
    source = models.CharField(max_length=100)
    location = models.CharField(max_length=100, unique=True)
    weather_date = models.DateField()

    class Meta:
        db_table = 'WEATHER'
class DataSet(models.Model):
    dataset_id = models.CharField(
        max_length=10,
        primary_key=True
    )
    frequency = models.CharField(max_length=50)
    type = models.CharField(
        max_length=20,
        choices=[
            ('Produce', 'Produce'),
            ('Yield', 'Yield'),
            ('Demand', 'Demand'),
            ('Weather', 'Weather'),
        ]
    )
    start_date = models.DateTimeField()
    end_date = models.DateTimeField()
    record_count = models.IntegerField(default=0)
    valid = models.BooleanField()
    forecast_id = models.CharField(max_length=10)
    admin_email = models.CharField(max_length=10)

    class Meta:
        db_table = 'DATASET'


class DemandForecast(models.Model):
    forecast_id = models.CharField(
        max_length=10,
        primary_key=True
    )
    forecast_date = models.DateTimeField()
    prediction_horizon = models.IntegerField(default=7)
    expected_demand_kg = models.DecimalField(
        max_digits=12,
        decimal_places=2
    )
    lower_bound = models.FloatField()
    upper_bound = models.FloatField()
    confidence_level = models.DecimalField(
        max_digits=3,
        decimal_places=2
    )
    model_used = models.CharField(max_length=255)
    generated_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        db_table = 'DEMANDFORECAST'
class HarvestRecommendation(models.Model):
    recommendation_id = models.CharField(
        max_length=10,
        primary_key=True
    )
    optimal_harvest_start = models.DateTimeField()
    optimal_harvest_end = models.DateTimeField()
    expected_demand_index = models.FloatField(default=0.0)
    confidence_score = models.FloatField()
    generated_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        db_table = 'HARVESTRECOMMENDATION'


class DataRecord(models.Model):
    record_id = models.CharField(
        max_length=10,
        primary_key=True
    )
    value = models.FloatField()
    record_date = models.DateTimeField()
    dataset_id = models.CharField(max_length=10)

    class Meta:
        db_table = 'DATARECORD'
class Views(models.Model):
    farmer_email = models.CharField(max_length=100)
    forecast_id = models.CharField(max_length=10)

    pk = models.CompositePrimaryKey(
        "farmer_email",
        "forecast_id"
    )

    class Meta:
        db_table = 'VIEWS'


class UsedIn(models.Model):
    weather_id = models.CharField(max_length=10)
    forecast_id = models.CharField(max_length=10)

    pk = models.CompositePrimaryKey(
        "weather_id",
        "forecast_id"
    )

    class Meta:
        db_table = 'USED_IN'


class PartOf(models.Model):
    dataset_id = models.CharField(max_length=10)
    weather_id = models.CharField(max_length=10)

    pk = models.CompositePrimaryKey(
        "dataset_id",
        "weather_id"
    )

    class Meta:
        db_table = 'PART_OF'


class For(models.Model):
    produce_id = models.CharField(max_length=10)
    forecast_id = models.CharField(max_length=10)

    pk = models.CompositePrimaryKey(
        "produce_id",
        "forecast_id"
    )

    class Meta:
        db_table = 'FOR'
class Notification(models.Model):
    notification_id = models.CharField(max_length=10, primary_key=True)
    recipient_email = models.CharField(max_length=100)
    title = models.CharField(max_length=150)
    content = models.TextField()
    notification_type = models.CharField(
        max_length=20,
        choices=[
            ('accepted', 'accepted'),
            ('new-agreement', 'new-agreement'),
            ('pending', 'pending'),
            ('rejected', 'rejected'),
            ('agreement-created', 'agreement-created'),
        ],
        default='pending',
    )
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'NOTIFICATION'


class AgriculturalSalesDataset3(models.Model):
    region = models.CharField(max_length=100)
    year = models.IntegerField()
    month = models.IntegerField()
    product = models.CharField(max_length=100)
    product_package = models.CharField(max_length=100)
    quantity = models.FloatField()
    price = models.FloatField()

    class Meta:
        db_table = 'AGRICULTURALSALES_DATASET3'
        unique_together = (
            "region",
            "year",
            "month",
            "product",
            "product_package",
        )

    def __str__(self):
        return f"{self.region} - {self.product} - {self.year}/{self.month:02d}"        