from django.db import migrations


class Migration(migrations.Migration):
    """Remove a coluna de coordenada de `colar` (o relatório de heatmap não será feito).

    O model é `managed = False`, então o RemoveField sozinho não altera o banco: o SQL real
    vai em `database_operations` e o estado do model em `state_operations`.
    Atenção: o DROP apaga os dados da coluna; o reverse só recria a coluna vazia.
    """

    dependencies = [
        ("rebanho", "0003_colar_col_data_hora"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.RunSQL(
                    sql=["ALTER TABLE public.colar DROP COLUMN IF EXISTS col_coordenada;"],
                    reverse_sql=["ALTER TABLE public.colar ADD COLUMN IF NOT EXISTS col_coordenada geometry;"],
                ),
            ],
            state_operations=[
                migrations.RemoveField(
                    model_name="colar",
                    name="col_coordenada",
                ),
            ],
        ),
    ]