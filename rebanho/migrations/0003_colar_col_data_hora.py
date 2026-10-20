import django.db.models.functions.datetime
from django.db import migrations, models


class Migration(migrations.Migration):
    """Adiciona a hora da última leitura em `colar`.

    O model é `managed = False`, então o AddField sozinho não altera o banco: o SQL real
    vai em `database_operations` (idempotente) e o estado do model em `state_operations`.
    Linhas existentes ficam NULL (não sabemos quando foram lidas); novas recebem now().
    """

    dependencies = [
        ("rebanho", "0002_alter_colar_options_alter_raca_options_and_more"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunSQL(
                    sql=[
                        "ALTER TABLE public.colar ADD COLUMN IF NOT EXISTS col_data_hora timestamptz;",
                        "ALTER TABLE public.colar ALTER COLUMN col_data_hora SET DEFAULT now();",
                    ],
                    reverse_sql=[
                        "ALTER TABLE public.colar DROP COLUMN IF EXISTS col_data_hora;",
                    ],
                ),
            ],
            state_operations=[
                migrations.AddField(
                    model_name="colar",
                    name="col_data_hora",
                    field=models.DateTimeField(
                        blank=True, db_column="col_data_hora", db_default=django.db.models.functions.datetime.Now(), null=True,
                    ),
                ),
            ],
        ),
    ]
