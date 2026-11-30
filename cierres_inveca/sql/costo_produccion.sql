-- Costo de produccion por lote.
--
-- Traduccion de la consulta "Costo_Produccion" de Power Query.
--
-- Como funciona: en reng_aju cada ajuste de produccion (ajue_num) tiene
-- renglones de ENTRADA de producto terminado (tipo 'E-MODU') y renglones de
-- SALIDA de los componentes que se consumieron (tipo 'S-MODU'). Al cruzar
-- ambos por ajue_num se reparte el costo de cada componente entre las
-- unidades de producto terminado que salieron de ese lote:
--
--     costo_art = (costo unitario del componente * cantidad consumida)
--                 / cantidad de producto terminado
--
-- Parametro posicional (1): fecha_hasta. Acota feccom para que un cierre de
-- julio no incluya lotes de agosto. No lleva limite inferior a proposito: el
-- promedio movil de los ultimos 3 lotes necesita el historico anterior.
SELECT
    ra.ajue_num,
    ra.nro_lote,
    ra.feccom,
    ra.reng_num,
    ra.tipo                AS tipo_terminado,
    SMODU.tipo             AS tipo_componentes,
    ra.co_art              AS co_artterminado,
    SMODU.co_art           AS co_artcomponentes,
    a.art_des              AS art_terminado,
    ra.cost_unit_om,
    SMODU.art_des          AS art_componentes,
    CASE
        WHEN SMODU.art_des LIKE '%SIN IMPRESION%' THEN 'CAJA ALTA SIN IMPRESION'
        WHEN SMODU.art_des LIKE '%CON IMPRESION%' THEN 'CAJA ALTA CON IMPRESION'
        WHEN SMODU.art_des LIKE '%CAJAS%' AND SMODU.art_des LIKE '%BAJAS%' THEN 'CAJAS BAJAS'
        WHEN SMODU.art_des LIKE '%CAJA%' AND SMODU.art_des LIKE '%USADA%' THEN 'CAJA USADA'
        WHEN SMODU.art_des LIKE '%CAJAS%' AND SMODU.art_des LIKE '%P.T.NACIONAL%' THEN 'CAJAS EXPORTACION'
        WHEN SMODU.art_des LIKE '%ETIQUETAS%' OR SMODU.art_des LIKE '%TAPA%'
             OR SMODU.art_des LIKE '%PRECINTO%' OR SMODU.art_des LIKE '%BOTELLA%'
             OR SMODU.art_des LIKE '%MADUREX%' OR SMODU.art_des LIKE '%PIROSIL%'
             OR SMODU.art_des LIKE 'CINTA%' THEN 'EMPAQUETADO'
        WHEN SMODU.art_des LIKE 'DESPERDICIO%' THEN 'DESPERDICIO'
        WHEN SMODU.art_des LIKE 'BOLSAS%' THEN 'BOLSAS'
        WHEN SMODU.art_des LIKE 'SABORIZANTE%' THEN 'SABORIZANTE'
        WHEN SMODU.art_des LIKE 'MAQUILA%' THEN 'MAQUILA'
        WHEN SMODU.art_des LIKE 'GAS%' THEN 'GAS'
        WHEN SMODU.art_des LIKE 'Aceite%' THEN 'ACEITE'
        WHEN SMODU.art_des LIKE 'ME%' THEN 'MATERIAL DE EMPAQUE'
        WHEN SMODU.art_des LIKE '%INACTIVO%' THEN 'INACTIVO'
        WHEN SMODU.art_des LIKE '%CAJA%' OR SMODU.art_des LIKE '%MANGA%'
             OR SMODU.art_des LIKE '%UNIDAD%' THEN 'PRODUCTO TERMINADO'
        WHEN SMODU.art_des LIKE '%REBUSCO%' AND SMODU.art_des LIKE '%PLATANO%' THEN 'PLATANO REBUSCO'
        WHEN SMODU.art_des LIKE '%REVUELTO%' AND SMODU.art_des LIKE '%PLATANO%' THEN 'PLATANO REVUELTO'
        WHEN SMODU.art_des LIKE '%RIOJANA%' THEN 'PLATANO RIOJANA'
        WHEN SMODU.art_des LIKE '%YUCA%' OR SMODU.art_des LIKE '%YUCA CON CONCHA%' THEN 'YUCA'
        WHEN SMODU.art_des LIKE '%OCUMO%' THEN 'OCUMO'
        WHEN SMODU.art_des LIKE '%BATATA%' THEN 'BATATA'
        WHEN SMODU.art_des LIKE '%REMOLACHA%' THEN 'REMOLACHA'
        WHEN SMODU.art_des LIKE '%PELLETS DE CHICHARRON%' THEN 'CHICHARRON'
        WHEN SMODU.art_des LIKE '%NITROGENO%' THEN 'NITROGENO'
        ELSE 'OTROS'
    END AS Material,
    ra.total_art           AS total_artterminado,
    SMODU.total_art        AS total_componentes,
    ((SMODU.cost_unit_om * SMODU.total_art) / ra.total_art) AS costo_art,
    ((SMODU.cost_unit    * SMODU.total_art) / ra.total_art) AS costobs_art,
    ((SMODU.ult_cos_om   * SMODU.total_art) / ra.total_art) AS ultcosto_art,
    tb.tasa_bcv,
    tb.tasa_aux
FROM EMP014_A.DBO.reng_aju ra
    LEFT JOIN EMP014_A.DBO.art a       ON ra.co_art = a.co_art
    LEFT JOIN EMP009_A.dbo.KEY_PR k    ON a.CO_ART = k.CODIGO_PROFIT
    LEFT JOIN EMP014_A.dbo.tasa_bi tb  ON ra.feccom = tb.fecha
    LEFT JOIN (
        SELECT
            ra.ajue_num,
            ra.reng_num,
            ra.tipo,
            ra.co_art,
            a.art_des,
            ra.total_art,
            ra.cost_unit_om,
            ra.cost_unit,
            ra.ult_cos_om
        FROM EMP014_A.DBO.reng_aju ra
            LEFT JOIN EMP014_A.DBO.art a    ON ra.co_art = a.co_art
            LEFT JOIN EMP009_A.dbo.KEY_PR k ON a.CO_ART = k.CODIGO_PROFIT
        WHERE ra.tipo IN ('S-MODU')
    ) SMODU ON ra.ajue_num = SMODU.ajue_num
WHERE ra.tipo IN ('E-MODU')
  AND ra.feccom < CAST(? AS date);
