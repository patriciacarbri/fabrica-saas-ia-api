"""Second isolation layer: PostgreSQL row-level security.

Each request states who is asking and for which organization. Policies compare rows with
that context, so a query that forgets its filter still returns nothing from other tenants.
"""

from uuid import UUID

from django.db import connection, migrations, transaction

CURRENT_USER = "NULLIF(current_setting('app.user_id', true), '')::uuid"
CURRENT_ORGANIZATION = "NULLIF(current_setting('app.organization_id', true), '')::uuid"


def set_access_context(user_id: UUID, organization_id: UUID | None) -> None:
    """Bind the context to the current transaction, because connections are reused."""
    if not connection.in_atomic_block:
        raise RuntimeError("The access context requires an open transaction")
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT set_config('app.user_id', %s, true),"
            " set_config('app.organization_id', %s, true)",
            [str(user_id), str(organization_id or "")],
        )


def discard_changes() -> None:
    if connection.in_atomic_block:
        transaction.set_rollback(True)


def application_role_is_restricted() -> bool:
    """False when the connected role could bypass row-level security."""
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT NOT (r.rolsuper OR r.rolbypassrls) AND NOT EXISTS ("
            "  SELECT 1 FROM pg_class c WHERE c.relrowsecurity"
            "  AND pg_has_role(current_user, c.relowner, 'MEMBER'))"
            " FROM pg_roles r WHERE r.rolname = current_user"
        )
        return bool(cursor.fetchone()[0])


def isolate_by_organization(table: str, column: str = "organization_id") -> migrations.RunSQL:
    """Migration operation that every table holding tenant data must include."""
    rule = f"{column} = {CURRENT_ORGANIZATION}"
    return migrations.RunSQL(
        sql=[
            f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY",
            f"CREATE POLICY tenant_isolation ON {table} USING ({rule}) WITH CHECK ({rule})",
        ],
        reverse_sql=[
            f"DROP POLICY tenant_isolation ON {table}",
            f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY",
        ],
    )
