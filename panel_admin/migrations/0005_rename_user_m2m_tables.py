from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('panel_admin', '0004_productreviewimage'),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunSQL(
                    sql='ALTER TABLE kopmas_users_groups RENAME TO users_groups;',
                    reverse_sql='ALTER TABLE users_groups RENAME TO kopmas_users_groups;',
                ),
                migrations.RunSQL(
                    sql='ALTER TABLE kopmas_users_user_permissions RENAME TO users_user_permissions;',
                    reverse_sql='ALTER TABLE users_user_permissions RENAME TO kopmas_users_user_permissions;',
                ),
            ],
            state_operations=[
                migrations.AlterField(
                    model_name='user',
                    name='groups',
                    field=models.ManyToManyField(
                        blank=True,
                        db_table='users_groups',
                        help_text='The groups this user belongs to. A user will get all permissions granted to each of their groups.',
                        related_name='user_set',
                        related_query_name='user',
                        to='auth.group',
                        verbose_name='groups',
                    ),
                ),
                migrations.AlterField(
                    model_name='user',
                    name='user_permissions',
                    field=models.ManyToManyField(
                        blank=True,
                        db_table='users_user_permissions',
                        help_text='Specific permissions for this user.',
                        related_name='user_set',
                        related_query_name='user',
                        to='auth.permission',
                        verbose_name='user permissions',
                    ),
                ),
            ],
        ),
    ]
