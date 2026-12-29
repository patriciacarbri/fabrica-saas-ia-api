from django.db import migrations

from shared.database import isolate_by_organization


class Migration(migrations.Migration):
    dependencies = [("audit", "0001_initial")]

    operations = [isolate_by_organization("audit_auditevent")]
