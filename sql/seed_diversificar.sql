-- =====================================================================
-- Diversificação dos dados — PI Vacas Leiteiras
-- Rodar no Supabase: SQL Editor > New query > colar > Run.
--
-- Complementa o seed_supabase.sql (pode rodar com ou sem ele; sem ele, só as raças/vacas
-- novas e o que depende delas são criadas). Não apaga nada. É seguro rodar mais de uma vez:
-- raças, vacas, coleiras ligadas e ordenhas não duplicam, e coleiras livres, sensores e
-- alertas só são "completados" até uma quantidade-alvo.
--
-- O que acrescenta (ver colares/services.py e relatorios/services.py):
--   Raças ........ Pardo-Suíço, Guzerá, Sindi, Ayrshire
--   Vacas ........ +17 (novilha, bezerra, vacas velhas, 2 inativas), em 7 raças
--   Coleiras ..... normais, com febre, com temperatura baixa, com leitura atrasada (horas/dias),
--                  vinculada sem nenhuma leitura, 4 livres (aparecem como "Inativa") e
--                  uma vaca ativa sem coleira
--   Ordenhas ..... produção alta, média e baixa; vacas novas com poucos dias; falhas de
--                  ordenha esporádicas; histórico de vacas inativas
--   Sensores ..... faixas ideais, altas, baixas e sensores sem leitura (até 12 no total)
--   Alertas ...... espalhados pelos últimos 14 dias (até 22 no total)
--
-- As datas são relativas a now(), então os gráficos de "últimos 7 dias" continuam cheios.
-- =====================================================================

BEGIN;

-- ---------------------------------------------------------------------
-- 1) Raças novas
-- ---------------------------------------------------------------------
INSERT INTO raca (rac_nome)
SELECT v.nome
FROM (VALUES ('Pardo-Suíço'), ('Guzerá'), ('Sindi'), ('Ayrshire')) AS v(nome)
WHERE NOT EXISTS (SELECT 1 FROM raca r WHERE r.rac_nome = v.nome);

-- Raças do seed anterior, caso ele não tenha sido rodado (são usadas logo abaixo).
INSERT INTO raca (rac_nome)
SELECT v.nome
FROM (VALUES ('Holandesa'), ('Jersey'), ('Girolando'), ('Gir Leiteiro')) AS v(nome)
WHERE NOT EXISTS (SELECT 1 FROM raca r WHERE r.rac_nome = v.nome);

-- ---------------------------------------------------------------------
-- 2) Vacas novas (15 ativas + 2 inativas)
--    Neblina e Tulipa são jovens: pouca ou nenhuma ordenha.
-- ---------------------------------------------------------------------
INSERT INTO vaca (vac_nome, vac_nascimento, vac_rac_id, vac_ativa)
SELECT v.nome, v.nasc::date, r.rac_id, v.ativa
FROM (VALUES
    ('Aurora',     '2017-05-03', 'Pardo-Suíço', true),
    ('Jabuticaba', '2021-09-12', 'Pardo-Suíço', true),
    ('Neblina',    '2023-04-20', 'Pardo-Suíço', true),
    ('Pérola',     '2018-08-30', 'Guzerá',      true),
    ('Esmeralda',  '2019-02-11', 'Guzerá',      true),
    ('Cigana',     '2016-12-05', 'Guzerá',      true),
    ('Dengosa',    '2022-06-17', 'Sindi',       true),
    ('Lua',        '2020-03-28', 'Sindi',       true),
    ('Rosinha',    '2021-11-09', 'Ayrshire',    true),
    ('Safira',     '2019-07-22', 'Ayrshire',    true),
    ('Malhada',    '2020-12-02', 'Holandesa',   true),
    ('Duquesa',    '2018-06-06', 'Holandesa',   true),
    ('Biscoito',   '2023-01-25', 'Jersey',      true),
    ('Faceira',    '2021-03-15', 'Girolando',   true),
    ('Tulipa',     '2024-02-10', 'Girolando',   true),
    ('Ciumenta',   '2015-01-14', 'Ayrshire',    false),
    ('Barroca',    '2014-10-09', 'Gir Leiteiro', false)
) AS v(nome, nasc, raca, ativa)
JOIN raca r ON r.rac_nome = v.raca
WHERE NOT EXISTS (SELECT 1 FROM vaca x WHERE x.vac_nome = v.nome);

-- ---------------------------------------------------------------------
-- 3) Coleiras das vacas novas (uma por vaca; Tulipa fica SEM coleira)
--    Faixa normal: 37,5 a 39,5 °C | leitura "atrasada": mais de 1 hora
--      Pérola 40,4 e Rosinha 39,7 .... temperatura anormal (alta)
--      Cigana 37,2 .................. temperatura anormal (baixa) e leitura atrasada
--      Esmeralda e Malhada .......... leitura atrasada (3 horas e 2 dias)
--      Lua .......................... vinculada, mas nunca reportou (sem leitura)
-- ---------------------------------------------------------------------
INSERT INTO colar (col_vac_id, col_temperatura, col_data_hora)
SELECT va.vac_id, c.temp, now() - c.atras
FROM (VALUES
    ('Aurora',     38.6::float8, interval '6 minutes'),
    ('Jabuticaba', 39.3::float8, interval '20 minutes'),
    ('Neblina',    38.9::float8, interval '40 minutes'),
    ('Pérola',     40.4::float8, interval '5 minutes'),
    ('Esmeralda',  38.1::float8, interval '3 hours'),
    ('Cigana',     37.2::float8, interval '30 hours'),
    ('Dengosa',    38.4::float8, interval '9 minutes'),
    ('Lua',        NULL::float8, NULL::interval),
    ('Rosinha',    39.7::float8, interval '2 minutes'),
    ('Safira',     38.8::float8, interval '14 minutes'),
    ('Malhada',    38.5::float8, interval '2 days'),
    ('Duquesa',    38.2::float8, interval '11 minutes'),
    ('Biscoito',   38.9::float8, interval '7 minutes'),
    ('Faceira',    39.0::float8, interval '12 minutes')
) AS c(nome, temp, atras)
JOIN vaca va ON va.vac_nome = c.nome AND va.vac_ativa
WHERE NOT EXISTS (SELECT 1 FROM colar x WHERE x.col_vac_id = va.vac_id);

-- ---------------------------------------------------------------------
-- 4) Coleiras livres (sem vaca): no sistema aparecem como "Inativa".
--    Completa até 4 coleiras livres, com históricos diferentes.
-- ---------------------------------------------------------------------
WITH faltam AS (
    SELECT GREATEST(0, 4 - count(*))::int AS n FROM colar WHERE col_vac_id IS NULL
)
INSERT INTO colar (col_vac_id, col_temperatura, col_data_hora)
SELECT NULL::bigint, v.temp, v.hora
FROM (VALUES
    (1, 38.5::float8, now() - interval '5 days'),     -- foi devolvida há alguns dias
    (2, NULL::float8, NULL::timestamptz),             -- nova, nunca usada
    (3, NULL::float8, NULL::timestamptz),             -- nova, nunca usada
    (4, 39.1::float8, now() - interval '12 days')     -- guardada há mais tempo
) AS v(ordem, temp, hora), faltam
WHERE v.ordem <= faltam.n;

-- ---------------------------------------------------------------------
-- 5) Ajustes em coleiras que já existiam (só atuam se a vaca existir).
--    São valores absolutos, então repetir não muda o resultado.
--      Caramelo ... leitura atrasada (3 horas)
--      Moreninha .. leitura atrasada (26 horas)
--      Tereza ..... temperatura levemente alta (39,8 °C)
--      Pintada .... coleira sem leitura
-- ---------------------------------------------------------------------
UPDATE colar SET col_temperatura = 39.1, col_data_hora = now() - interval '3 hours'
WHERE col_vac_id = (SELECT vac_id FROM vaca WHERE vac_nome = 'Caramelo' AND vac_ativa);

UPDATE colar SET col_data_hora = now() - interval '26 hours'
WHERE col_vac_id = (SELECT vac_id FROM vaca WHERE vac_nome = 'Moreninha' AND vac_ativa);

UPDATE colar SET col_temperatura = 39.8, col_data_hora = now() - interval '8 minutes'
WHERE col_vac_id = (SELECT vac_id FROM vaca WHERE vac_nome = 'Tereza' AND vac_ativa);

UPDATE colar SET col_temperatura = NULL, col_data_hora = NULL
WHERE col_vac_id = (SELECT vac_id FROM vaca WHERE vac_nome = 'Pintada' AND vac_ativa);

-- ---------------------------------------------------------------------
-- 6) Ordenhas das vacas novas: 2 por dia (06h e 17h, horário de Brasília).
--    `dias` = quantos dias de histórico cada vaca tem; Tulipa (bezerra) não tem nenhum.
--    Algumas ordenhas da tarde são puladas (falha de ordenha), de forma determinística.
--    Produção-base por ordenha: Aurora e Maravilha-like altas, Cigana/Lua/Safira baixas.
-- ---------------------------------------------------------------------
INSERT INTO ordenha (ord_vac_id, ord_litros, ord_data_hora)
SELECT
    va.vac_id,
    round((b.base + 1.3 * sin(d.dia * 1.9 + va.vac_id + h.hora))::numeric, 1)::float8,
    ((((now() AT TIME ZONE 'America/Sao_Paulo')::date - d.dia) + h.hora * interval '1 hour')
        AT TIME ZONE 'America/Sao_Paulo')
FROM (VALUES
    ('Aurora',     19.8, 14), ('Jabuticaba', 16.2, 14), ('Neblina',     8.4,  4),
    ('Pérola',     12.6, 14), ('Esmeralda',  14.9, 14), ('Cigana',       6.7, 14),
    ('Dengosa',    11.8, 14), ('Lua',         7.9, 14), ('Rosinha',     15.7, 14),
    ('Safira',      8.8, 14), ('Malhada',    17.1, 14), ('Duquesa',     18.4, 14),
    ('Biscoito',   10.3, 10), ('Faceira',    13.5, 14)
) AS b(nome, base, dias)
JOIN vaca va ON va.vac_nome = b.nome AND va.vac_ativa
CROSS JOIN generate_series(0, 13) AS d(dia)
CROSS JOIN (VALUES (6), (17)) AS h(hora)
WHERE d.dia < b.dias
  AND ((((now() AT TIME ZONE 'America/Sao_Paulo')::date - d.dia) + h.hora * interval '1 hour')
        AT TIME ZONE 'America/Sao_Paulo') <= now()
  AND NOT (h.hora = 17 AND (va.vac_id + d.dia) % 9 = 0)          -- falha de ordenha esporádica
  AND NOT EXISTS (
      SELECT 1 FROM ordenha o
      WHERE o.ord_vac_id = va.vac_id
        AND o.ord_data_hora = ((((now() AT TIME ZONE 'America/Sao_Paulo')::date - d.dia)
                + h.hora * interval '1 hour') AT TIME ZONE 'America/Sao_Paulo')
  );

-- Histórico de vacas inativas: produziram até ~3 semanas atrás (não entram nos relatórios,
-- que olham só vacas ativas, mas deixam a base mais realista).
INSERT INTO ordenha (ord_vac_id, ord_litros, ord_data_hora)
SELECT
    va.vac_id,
    round((b.base + 1.0 * sin(d.dia * 1.3 + va.vac_id))::numeric, 1)::float8,
    ((((now() AT TIME ZONE 'America/Sao_Paulo')::date - d.dia) + interval '6 hours')
        AT TIME ZONE 'America/Sao_Paulo')
FROM (VALUES ('Ciumenta', 9.5), ('Barroca', 7.2)) AS b(nome, base)
JOIN vaca va ON va.vac_nome = b.nome
CROSS JOIN generate_series(21, 30) AS d(dia)
WHERE NOT EXISTS (
      SELECT 1 FROM ordenha o
      WHERE o.ord_vac_id = va.vac_id
        AND o.ord_data_hora = ((((now() AT TIME ZONE 'America/Sao_Paulo')::date - d.dia)
                + interval '6 hours') AT TIME ZONE 'America/Sao_Paulo')
  );

-- ---------------------------------------------------------------------
-- 7) Sensores: completa até 12 leituras, com faixas variadas.
--    Umidade ideal 60–80 % | pH ideal 6,5–7,5 | alguns sensores sem leitura.
-- ---------------------------------------------------------------------
WITH faltam AS (
    SELECT GREATEST(0, 12 - count(*))::int AS n FROM sensor
)
INSERT INTO sensor (sen_temperatura, sen_umidade, sen_ph, sen_data_hora)
SELECT v.temp, v.umid, v.ph, v.hora
FROM (VALUES
    (1, 21.5::float8, 61.0::float8, 6.6::float8, now() - interval '8 minutes'),    -- ideal, no limite
    (2, 33.2::float8, 79.5::float8, 7.4::float8, now() - interval '12 minutes'),   -- ideal, no limite
    (3, 35.0::float8, 91.0::float8, 7.9::float8, now() - interval '3 minutes'),    -- umidade e pH altos
    (4, 19.8::float8, 44.0::float8, 5.8::float8, now() - interval '15 minutes'),   -- umidade e pH baixos
    (5, 27.4::float8, NULL::float8, 7.0::float8, now() - interval '1 hour'),       -- sem leitura de umidade
    (6, 28.1::float8, 70.0::float8, NULL::float8, now() - interval '2 hours'),     -- sem leitura de pH
    (7, 24.0::float8, 65.5::float8, 6.9::float8, now() - interval '30 minutes')    -- ideal
) AS v(ordem, temp, umid, ph, hora), faltam
WHERE v.ordem <= faltam.n;

-- ---------------------------------------------------------------------
-- 8) Alertas: completa até 22, espalhados pelos últimos 14 dias
--    (parte fica fora da janela de 7 dias do painel).
-- ---------------------------------------------------------------------
WITH faltam AS (
    SELECT GREATEST(0, 22 - count(*))::int AS n FROM alerta
)
INSERT INTO alerta (ale_campo, ale_valor, ale_data_hora)
SELECT v.campo, v.valor, v.hora
FROM (VALUES
    (1,  'temperatura', 40.4::float8, now() - interval '5 minutes'),
    (2,  'temperatura', 39.7::float8, now() - interval '2 minutes'),
    (3,  'umidade',     91.0::float8, now() - interval '3 minutes'),
    (4,  'ph',           7.9::float8, now() - interval '3 minutes'),
    (5,  'ph',           5.8::float8, now() - interval '15 minutes'),
    (6,  'umidade',     44.0::float8, now() - interval '15 minutes'),
    (7,  'temperatura', 36.8::float8, now() - interval '6 hours'),
    (8,  'umidade',     88.2::float8, now() - interval '14 hours'),
    (9,  'temperatura', 40.9::float8, now() - interval '1 day 2 hours'),
    (10, 'ph',           8.3::float8, now() - interval '2 days 5 hours'),
    (11, 'umidade',     47.5::float8, now() - interval '3 days'),
    (12, 'temperatura', 40.1::float8, now() - interval '4 days 8 hours'),
    (13, 'ph',           6.0::float8, now() - interval '6 days'),
    (14, 'temperatura', 41.2::float8, now() - interval '8 days'),
    (15, 'umidade',     93.0::float8, now() - interval '9 days 3 hours'),
    (16, 'ph',           8.0::float8, now() - interval '11 days'),
    (17, 'temperatura', 36.5::float8, now() - interval '13 days')
) AS v(ordem, campo, valor, hora), faltam
WHERE v.ordem <= faltam.n;

COMMIT;

-- ---------------------------------------------------------------------
-- Conferência rápida (descomente para rodar)
-- ---------------------------------------------------------------------
-- SELECT 'raca' t, count(*) FROM raca UNION ALL
-- SELECT 'vaca ativa', count(*) FROM vaca WHERE vac_ativa UNION ALL
-- SELECT 'vaca inativa', count(*) FROM vaca WHERE NOT vac_ativa UNION ALL
-- SELECT 'colar vinculada', count(*) FROM colar WHERE col_vac_id IS NOT NULL UNION ALL
-- SELECT 'colar livre', count(*) FROM colar WHERE col_vac_id IS NULL UNION ALL
-- SELECT 'ordenha', count(*) FROM ordenha UNION ALL
-- SELECT 'sensor', count(*) FROM sensor UNION ALL
-- SELECT 'alerta', count(*) FROM alerta;
--
-- -- Vacas ativas sem coleira (deve listar Tulipa):
-- SELECT v.vac_nome FROM vaca v
-- LEFT JOIN colar c ON c.col_vac_id = v.vac_id
-- WHERE v.vac_ativa AND c.col_id IS NULL;
