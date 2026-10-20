from django.db import models
from django.db.models.functions import Now

# Tabelas já existiam no Supabase antes destes models (criadas fora do Django).
# Os nomes de campo (vac_id, rac_nome...) seguem o schema real do banco —
# não renomear sem também migrar a coluna no Postgres.
# managed = False: o schema é controlado pelo Supabase, o Django não cria nem altera as tabelas.


class Raca(models.Model):
    rac_id = models.BigAutoField(primary_key=True, db_column="rac_id")
    # varchar sem limite no Postgres (character_maximum_length é NULL) -> TextField.
    rac_nome = models.TextField(db_column="rac_nome")

    class Meta:
        managed = False
        db_table = "raca"
        verbose_name = "Raça"
        verbose_name_plural = "Raças"

    def __str__(self):
        return self.rac_nome


class Vaca(models.Model):
    vac_id = models.BigAutoField(primary_key=True, db_column="vac_id")
    vac_nome = models.TextField(db_column="vac_nome", null=True, blank=True)
    vac_nascimento = models.DateField(db_column="vac_nascimento", null=True, blank=True)
    vac_rac = models.ForeignKey(
        Raca, db_column="vac_rac_id", on_delete=models.PROTECT,
        null=True, blank=True, related_name="vacas",
    )
    vac_ativa = models.BooleanField(db_column="vac_ativa")

    class Meta:
        managed = False
        db_table = "vaca"
        verbose_name = "Vaca"
        verbose_name_plural = "Vacas"

    def __str__(self):
        return self.vac_nome or f"Vaca #{self.vac_id}"


class Colar(models.Model):
    col_id = models.BigAutoField(primary_key=True, db_column="col_id")
    # Coluna real é `geometry` (PostGIS); mapeada como texto por enquanto
    # para não depender de GDAL/GEOS no ambiente de desenvolvimento.
    col_coordenada = models.TextField(db_column="col_coordenada", null=True, blank=True)
    col_temperatura = models.FloatField(db_column="col_temperatura", null=True, blank=True)
    # FK simples (não OneToOne): o banco não tem UNIQUE em col_vac_id,
    # então nada garante 1 coleira por vaca a nível de schema.
    col_vac = models.ForeignKey(
        Vaca, db_column="col_vac_id", on_delete=models.SET_NULL,
        null=True, blank=True, related_name="colares",
    )
    # Hora da última leitura da coleira. Linhas anteriores à coluna ficam NULL (data desconhecida).
    col_data_hora = models.DateTimeField(db_column="col_data_hora", null=True, blank=True, db_default=Now())

    class Meta:
        managed = False
        db_table = "colar"
        verbose_name = "Coleira"
        verbose_name_plural = "Coleiras"

    def __str__(self):
        return f"Coleira #{self.col_id}"