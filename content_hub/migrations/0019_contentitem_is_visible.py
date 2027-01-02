# Generated manually to add ContentItem.is_visible

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('content_hub', '0018_aboutcontent_body_html'),
    ]

    operations = [
        migrations.AddField(
            model_name='contentitem',
            name='is_visible',
            field=models.BooleanField(
                default=True,
                help_text='Uncheck to hide this resource from the public Resource Hub',
            ),
        ),
    ]
