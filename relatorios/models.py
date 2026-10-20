from django.db import models
from django.db.models.functions import Now

from rebanho.models import Vaca

# Tabelas já existiam no Supabase antes destes models (criadas fora do Django).
# Os nomes de campo (sen_id, ord_vac_id...) seguem o schema real do banco —
# não renomear sem também migrar a coluna no Postgres.
# managed = False: o schema é controlado pelo Supabase, o Django não cria nem altera as tabelas.


class Sensor(models.Model):
    sen_id = models.BigAutoField(primary_key=True, db_column="sen_id")
    sen_temperatura = models.FloatField(db_column="sen_temperatura", null=True, blank=True)
    sen_umidade = models.FloatField(db_column="sen_umidade", null=True, blank=True)
    sen_ph = models.FloatField(db_column="sen_ph", null=True, blank=True)
    # Linhas anteriores à coluna ficam NULL (data desconhecida); novas recebem now() no banco.
    sen_data_hora = models.DateTimeField(db_column="sen_data_hora", null=True, blank=True, db_default=Now())

    class Meta:
        managed = False
        db_table = "sensor"
        verbose_name = "Sensor"
        verbose_name_plural = "Sensores"

    def __str__(self):
        return f"Sensor #{self.sen_id}"


class Ordenha(models.Model):
    ord_id = models.BigAutoField(primary_key=True, db_column="ord_id")
    ord_vac = models.ForeignKey(
        Vaca, db_column="ord_vac_id", on_delete=models.CASCADE, related_name="ordenhas",
    )
    ord_litros = models.FloatField(db_column="ord_litros", null=True, blank=True)
    ord_data_hora = models.DateTimeField(db_column="ord_data_hora", null=True, blank=True, db_default=Now())

    class Meta:
        managed = False
        db_table = "ordenha"
        verbose_name = "Ordenha"
        verbose_name_plural = "Ordenhas"

    def __str__(self):
        return f"Ordenha #{self.ord_id}"


class Alerta(models.Model):
    ale_id = models.BigAutoField(primary_key=True, db_column="ale_id")
    # varchar sem limite no Postgres (character_maximum_length é NULL) -> TextField.
    ale_campo = models.TextField(db_column="ale_campo")
    ale_valor = models.FloatField(db_column="ale_valor")
    ale_data_hora = models.DateTimeField(db_column="ale_data_hora", null=True, blank=True, db_default=Now())

    class Meta:
        managed = False
        db_table = "alerta"
        verbose_name = "Alerta"
        verbose_name_plural = "Alertas"

    def __str__(self):
        return f"Alerta #{self.ale_id} ({self.ale_campo})"