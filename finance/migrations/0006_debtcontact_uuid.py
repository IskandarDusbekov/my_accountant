import uuid

from django.db import migrations, models


def gen_uuids(apps, schema_editor):
    Contact = apps.get_model('finance', 'DebtContact')
    for c in Contact.objects.all():
        c.uuid = uuid.uuid4()
        c.save(update_fields=['uuid'])


class Migration(migrations.Migration):

    dependencies = [
        ('finance', '0005_budget'),
    ]

    operations = [
        # 1) Avval null bo'sh maydon qo'shamiz
        migrations.AddField(
            model_name='debtcontact',
            name='uuid',
            field=models.UUIDField(null=True, editable=False),
        ),
        # 2) Har bir yozuvga alohida UUID beramiz
        migrations.RunPython(gen_uuids, migrations.RunPython.noop),
        # 3) Endi unique + default qilib mustahkamlaymiz
        migrations.AlterField(
            model_name='debtcontact',
            name='uuid',
            field=models.UUIDField(
                default=uuid.uuid4, editable=False, unique=True, db_index=True,
            ),
        ),
    ]
