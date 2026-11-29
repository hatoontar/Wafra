from django.db import migrations, models


def fill_in_existing_averages(apps, schema_editor):
    """Farms rated before FARMER.rating was kept up to date get their average now."""
    Farmer = apps.get_model('forecasting', 'Farmer')
    Rating = apps.get_model('forecasting', 'Rating')
    totals = {}
    for row in Rating.objects.all():
        total, count = totals.get(row.farmer_email, (0, 0))
        totals[row.farmer_email] = (total + float(row.score), count + 1)
    for email, (total, count) in totals.items():
        Farmer.objects.filter(email=email).update(rating=round(total / count, 1))


class Migration(migrations.Migration):
    """FARMER.rating was numeric(1,1), which only holds 0.0-0.9, so a farm's average
    (e.g. 4.5) could never be stored. numeric(2,1) holds 0.0-9.9. Only the size changes;
    the column was already in the ER."""

    dependencies = [
        ('forecasting', '0024_alter_rating_score'),
    ]

    operations = [
        migrations.AlterField(
            model_name='farmer',
            name='rating',
            field=models.DecimalField(decimal_places=1, default=0.0, max_digits=2, null=True),
        ),
        migrations.RunPython(fill_in_existing_averages, migrations.RunPython.noop),
    ]
