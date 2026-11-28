"""Amplía el precio unitario de compra de 2 a 4 decimales (subtotal editable que calcula el unitario).

Ampliar no pierde datos. Para revertir con precios de más de 2 decimales, redondearlos antes a 2 decimales.
"""
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('purchases', '0011_backfill_purchase_numbers'),
    ]

    operations = [
        migrations.AlterField(
            model_name='purchaseitemmodel',
            name='unit_price',
            field=models.DecimalField(decimal_places=4, max_digits=14),
        ),
    ]
