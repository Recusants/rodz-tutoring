# Generated manually to add ContactInfo.tiktok_url

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('content_hub', '0014_update_social_links'),
    ]

    operations = [
        migrations.AddField(
            model_name='contactinfo',
            name='tiktok_url',
            field=models.URLField(blank=True, default='https://www.tiktok.com/@rodztutoring'),
        ),
    ]
