from django.db import migrations, models


class Migration(migrations.Migration):
    """RATING.score was numeric(1,1), which only holds 0.0-0.9, so no 1-5 star rating could
    ever be saved. numeric(2,1) holds 0.0-9.9."""

    dependencies = [
        ('forecasting', '0023_delete_cropdemandrequests_delete_quantitiesandprices'),
    ]

    operations = [
        migrations.AlterField(
            model_name='rating',
            name='score',
            field=models.DecimalField(decimal_places=1, default=0.0, max_digits=2),
        ),
    ]
