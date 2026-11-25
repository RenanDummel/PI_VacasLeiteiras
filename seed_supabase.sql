-- =====================================================================
-- Seed de dados de demonstração — PI Vacas Leiteiras
-- Rodar no Supabase: SQL Editor > New query > colar > Run.
--
-- As datas são relativas a now(), então os gráficos de "últimos 7 dias"
-- e os alertas recentes aparecem preenchidos, não importa quando rodar.
--
-- Cenários cobertos (ver relatorios/services.py):
--   Normal · Temperatura anormal · Produção baixa · Investigar
--   (temp. anormal + produção baixa) · Sem leitura (vaca sem coleira)
--   umidade/pH ideal, alta e baixa · vaca inativa
-- =====================================================================

BEGIN;

-- ---------------------------------------------------------------------
-- (OPCIONAL) Limpar tudo antes de popular. Descomente para recomeçar do
-- zero. ATENÇÃO: apaga TODOS os dados dessas tabelas.
-- ---------------------------------------------------------------------
-- TRUNCATE alerta, ordenha, sensor, colar, vaca, raca RESTART IDENTITY CASCADE;

-- ---------------------------------------------------------------------
-- Raças
-- ---------------------------------------------------------------------
INSERT INTO raca (rac_nome)
SELECT v.nome
FROM (VALUES ('Holandesa'), ('Jersey'), ('Girolando'), ('Gir Leiteiro')) AS v(nome)
WHERE NOT EXISTS (SELECT 1 FROM raca r WHERE r.rac_nome = v.nome);

-- ---------------------------------------------------------------------
-- Vacas (12 ativas + 1 inativa)
-- ---------------------------------------------------------------------
INSERT INTO vaca (vac_nome, vac_nascimento, vac_rac_id, vac_ativa)
SELECT v.nome, v.nasc::date, r.rac_id, v.ativa
FROM (VALUES
    ('Mimosa',    '2019-03-12', 'Holandesa',    true),
    ('Estrela',   '2020-07-04', 'Holandesa',    true),
    ('Bonita',    '2018-11-23', 'Holandesa',    true),
    ('Maravilha', '2021-01-30', 'Holandesa',    true),
    ('Pintada',   '2020-05-17', 'Jersey',       true),
    ('Caramelo',  '2019-09-09', 'Jersey',       true),
    ('Flor',      '2022-02-14', 'Jersey',       true),
    ('Serena',    '2019-12-01', 'Girolando',    true),
    ('Tereza',    '2020-10-21', 'Girolando',    true),
    ('Jandira',   '2021-06-08', 'Girolando',    true),
    ('Moreninha', '2018-04-25', 'Gir Leiteiro', true),
    ('Princesa',  '2022-08-19', 'Gir Leiteiro', true),
    ('Velha Sultana', '2013-02-02', 'Holandesa', false)
) AS v(nome, nasc, raca, ativa)
JOIN raca r ON r.rac_nome = v.raca
WHERE NOT EXISTS (SELECT 1 FROM vaca x WHERE x.vac_nome = v.nome);

-- ---------------------------------------------------------------------
-- Coleiras (uma por vaca; Princesa fica SEM coleira -> "Sem leitura")
-- Faixa normal: 37,5 a 39,5 °C
--   Bonita 40,3 e Serena 40,8 -> temperatura anormal
--   Flor 36,9 -> temperatura baixa
-- ---------------------------------------------------------------------
INSERT INTO colar (col_vac_id, col_temperatura, col_data_hora)
SELECT va.vac_id, c.temp, now() - c.atras
FROM (VALUES
    ('Mimosa',    38.4, interval '4 minutes'),
    ('Estrela',   38.9, interval '7 minutes'),
    ('Bonita',    40.3, interval '3 minutes'),
    ('Maravilha', 38.6, interval '12 minutes'),
    ('Pintada',   38.2, interval '9 minutes'),
    ('Caramelo',  39.1, interval '15 minutes'),
    ('Flor',      36.9, interval '6 minutes'),
    ('Serena',    40.8, interval '2 minutes'),
    ('Tereza',    38.7, interval '11 minutes'),
    ('Jandira',   38.5, interval '5 minutes'),
    ('Moreninha', 39.0, interval '8 minutes')
) AS c(nome, temp, atras)
JOIN vaca va ON va.vac_nome = c.nome
WHERE NOT EXISTS (SELECT 1 FROM colar x WHERE x.col_vac_id = va.vac_id);

-- ---------------------------------------------------------------------
-- Ordenhas: 2 por dia (06h e 17h, horário de Brasília) nos últimos 14 dias.
-- Cada vaca tem uma produção-base (litros por ordenha) com variação diária.
-- Bases baixas (Serena, Jandira, Pintada) caem abaixo de 80% da média
-- do rebanho -> "Produção baixa" / "Investigar" (Serena também tem febre).
-- ---------------------------------------------------------------------
INSERT INTO ordenha (ord_vac_id, ord_litros, ord_data_hora)
SELECT
    va.vac_id,
    round((b.base + 1.1 * sin(d.dia * 1.7 + va.vac_id + h.hora))::numeric, 1)::float8,
    ((((now() AT TIME ZONE 'America/Sao_Paulo')::date - d.dia) + h.hora * interval '1 hour')
        AT TIME ZONE 'America/Sao_Paulo')
FROM (VALUES
    ('Mimosa',    15.5), ('Estrela',   16.8), ('Bonita',    14.2),
    ('Maravilha', 17.4), ('Pintada',    9.1), ('Caramelo',  13.6),
    ('Flor',      12.9), ('Serena',     7.8), ('Tereza',    14.8),
    ('Jandira',    8.9), ('Moreninha', 13.2), ('Princesa',  15.1)
) AS b(nome, base)
JOIN vaca va ON va.vac_nome = b.nome AND va.vac_ativa
CROSS JOIN generate_series(0, 13) AS d(dia)
CROSS JOIN (VALUES (6), (17)) AS h(hora)
WHERE ((((now() AT TIME ZONE 'America/Sao_Paulo')::date - d.dia) + h.hora * interval '1 hour')
        AT TIME ZONE 'America/Sao_Paulo') <= now()
  AND NOT EXISTS (
      SELECT 1 FROM ordenha o
      WHERE o.ord_vac_id = va.vac_id
        AND o.ord_data_hora = ((((now() AT TIME ZONE 'America/Sao_Paulo')::date - d.dia)
                + h.hora * interval '1 hour') AT TIME ZONE 'America/Sao_Paulo')
  );

-- ---------------------------------------------------------------------
-- Sensores do estábulo / bebedouro
-- Umidade ideal: 60–80 %   |   pH ideal: 6,5–7,5
--   sensor 3: umidade 86 (alta) e pH 8,1 (alto)
--   sensor 4: umidade 52 (baixa) e pH 6,1 (baixo)
-- ---------------------------------------------------------------------
INSERT INTO sensor (sen_temperatura, sen_umidade, sen_ph, sen_data_hora) VALUES
    (24.8, 68.0, 7.1, now() - interval '3 minutes'),
    (25.3, 72.5, 6.9, now() - interval '5 minutes'),
    (29.6, 86.0, 8.1, now() - interval '4 minutes'),
    (23.1, 52.0, 6.1, now() - interval '6 minutes'),
    (26.0, 75.0, 7.3, now() - interval '2 minutes');

-- ---------------------------------------------------------------------
-- Alertas recentes (campo: temperatura | umidade | ph)
-- ---------------------------------------------------------------------
INSERT INTO alerta (ale_campo, ale_valor, ale_data_hora) VALUES
    ('temperatura', 40.8, now() - interval '2 minutes'),
    ('temperatura', 40.3, now() - interval '3 minutes'),
    ('umidade',     86.0, now() - interval '4 minutes'),
    ('ph',           8.1, now() - interval '4 minutes'),
    ('ph',           6.1, now() - interval '3 hours'),
    ('umidade',     52.0, now() - interval '9 hours'),
    ('temperatura', 40.1, now() - interval '1 day 4 hours'),
    ('umidade',     84.5, now() - interval '2 days'),
    ('temperatura', 36.9, now() - interval '3 days 6 hours'),
    ('ph',           7.9, now() - interval '5 days');

COMMIT;

-- ---------------------------------------------------------------------
-- Conferência rápida
-- ---------------------------------------------------------------------
-- SELECT 'raca' t, count(*) FROM raca UNION ALL
-- SELECT 'vaca', count(*) FROM vaca UNION ALL
-- SELECT 'colar', count(*) FROM colar UNION ALL
-- SELECT 'ordenha', count(*) FROM ordenha UNION ALL
-- SELECT 'sensor', count(*) FROM sensor UNION ALL
-- SELECT 'alerta', count(*) FROM alerta;
