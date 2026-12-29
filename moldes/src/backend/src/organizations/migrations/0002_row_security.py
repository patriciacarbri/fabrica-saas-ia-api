from django.db import migrations

from shared.database import CURRENT_ORGANIZATION, CURRENT_USER, isolate_by_organization

# Before choosing an organization, a person may only list where they belong. The rules stop
# applying once an organization is active, so they never widen what a tenant request sees.
OWN_MEMBERSHIPS = f"{CURRENT_ORGANIZATION} IS NULL AND user_id = {CURRENT_USER}"
OWN_ORGANIZATIONS = (
    f"{CURRENT_ORGANIZATION} IS NULL AND id IN"
    f" (SELECT organization_id FROM organizations_membership WHERE user_id = {CURRENT_USER})"
)


class Migration(migrations.Migration):
    dependencies = [("organizations", "0001_initial")]

    operations = [
        isolate_by_organization("organizations_organization", column="id"),
        isolate_by_organization("organizations_membership"),
        isolate_by_organization("organizations_invitation"),
        migrations.RunSQL(
            sql=[
                "CREATE POLICY own_memberships ON organizations_membership"
                f" FOR SELECT USING ({OWN_MEMBERSHIPS})",
                "CREATE POLICY own_organizations ON organizations_organization"
                f" FOR SELECT USING ({OWN_ORGANIZATIONS})",
            ],
            reverse_sql=[
                "DROP POLICY own_organizations ON organizations_organization",
                "DROP POLICY own_memberships ON organizations_membership",
            ],
        ),
    ]
