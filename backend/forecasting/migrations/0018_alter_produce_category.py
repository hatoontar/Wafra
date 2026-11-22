from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('forecasting', '0017_weather_date_and_unique_location'),
    ]

    operations = [
        migrations.AlterField(
            model_name='produce',
            name='category',
            field=models.CharField(choices=[('Vegetables', 'Vegetables'), ('Fruits', 'Fruits'), ('Dates', 'Dates'), ('Leafy Greens', 'Leafy Greens'), ('Grains and Legumes', 'Grains and Legumes'), ('Fodder', 'Fodder')], max_length=30),
        ),
    ]
