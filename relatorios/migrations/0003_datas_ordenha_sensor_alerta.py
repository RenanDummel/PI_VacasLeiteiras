import django.db.models.functions.datetime
from django.db import migrations, models


def _coluna(tabela, coluna, indice):
    """SQL idempotente: coluna nullable + DEFAULT now() + índice para consultas por período.

    A coluna nasce NULL (e só depois ganha o DEFAULT) para que as linhas já existentes não
    sejam carimbadas com a data de hoje, que seria uma data falsa.
    """
    return (
        [
            f"ALTER TABLE public.{tabela} ADD COLUMN IF NOT EXISTS {coluna} timestamptz;",
            f"ALTER TABLE public.{tabela} ALTER COLUMN {coluna} SET DEFAULT now();",
            f"CREATE INDEX IF NOT EXISTS {indice} ON public.{tabela} ({coluna});",
        ],
        [
            f"DROP INDEX IF EXISTS public.{indice};",
            f"ALTER TABLE public.{tabela} DROP COLUMN IF EXISTS {coluna};",
        ],
    )


def _campo(coluna):
    return models.DateTimeField(
        blank=True, db_column=coluna, null=True, db_default=django.db.models.functions.datetime.Now(),
    )


class Migration(migrations.Migration):
    """Adiciona data/hora a `ordenha`, `sensor` e `alerta`.

    Os models são `managed = False`: o SQL real vai em `database_operations` e o estado dos
    models em `state_operations`, para a migration refletir o que existe no banco.
    """

    dependencies = [
        ("relatorios", "0002_alter_alerta_options_alter_ordenha_options_and_more"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunSQL(sql=sql, reverse_sql=reverse)
                for sql, reverse in (
                    _coluna("ordenha", "ord_data_hora", "ordenha_ord_data_hora_idx"),
                    _coluna("sensor", "sen_data_hora", "sensor_sen_data_hora_idx"),
                    _coluna("alerta", "ale_data_hora", "alerta_ale_data_hora_idx"),
                )
            ],
            state_operations=[
                migrations.AddField(model_name="ordenha", name="ord_data_hora", field=_campo("ord_data_hora")),
                migrations.AddField(model_name="sensor", name="sen_data_hora", field=_campo("sen_data_hora")),
                migrations.AddField(model_name="alerta", name="ale_data_hora", field=_campo("ale_data_hora")),
            ],
        ),
    ]
