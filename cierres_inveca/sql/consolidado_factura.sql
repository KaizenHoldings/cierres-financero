-- Bloque FACTURA del Consolidado.
-- Equivale a la consulta Sql.Database de la tabla "FACTURA" en Power Query,
-- mas el paso M "Personalizada agregada" (Descuento Monto Dl).
-- Granularidad: un renglon de factura.
--
-- Parametros posicionales (2): fecha_inicio, fecha_fin.
-- El rango es [inicio, fin) -- fin es el primer dia del mes SIGUIENTE, para no
-- perder registros del ultimo dia que traigan hora distinta de 00:00.
WITH rango AS (
    SELECT CAST(? AS date) AS ini, CAST(? AS date) AS fin
),
base AS (
    SELECT DISTINCT
        'FACT' AS TIPO_DOC,
        R.FACT_NUM,
        F.FEC_EMIS,
        F.FEC_VENC,
        F.CO_CLI,
        CL.CLI_DES,
        CL.RIF,
        CL.TELEFONOS,
        CL.TIPO,
        F.CO_VEN,
        V.VEN_DES,
        t.des_tipo,
        R.CO_ART,
        A.ART_DES,
        CONVERT(decimal(15, 0), R.TOTAL_ART) AS total_art,
        r.co_alma,
        al.des_sub,
        R.PREC_VTA,
        R.RENG_NETO,
        F.TASA,
        tb.tasa_aux AS tasa_paralelo,
        CONVERT(decimal(18, 2), (F.TASA + TB.TASA_AUX) / 2) AS tasa_promedio,
        CONVERT(decimal(18, 2), (R.PREC_VTA / F.TASA)) AS PREC_USD,
        CONVERT(decimal(18, 2), R.RENG_NETO / F.TASA) AS NETO_USD,
        CONVERT(decimal(18, 2), R.RENG_NETO / tb.tasa_aux) AS NETO_PRL,
        ISNULL(
            CASE
                WHEN TRY_CAST(LTRIM(RTRIM(r.porc_desc)) AS decimal(18, 2)) = 0 THEN 0
                ELSE TRY_CAST(LTRIM(RTRIM(r.porc_desc)) AS decimal(18, 2))
            END, 0) AS descuento,
        ISNULL(
            CASE
                WHEN TRY_CAST(LTRIM(RTRIM(r.porc_desc)) AS decimal(18, 2)) = 0
                    THEN CONVERT(decimal(18, 2), R.RENG_NETO / F.TASA)
                WHEN TRY_CAST(LTRIM(RTRIM(r.porc_desc)) AS decimal(18, 2)) = 100
                    THEN CONVERT(decimal(18, 2), ((r.prec_vta * r.total_art) / F.TASA))
                ELSE CONVERT(decimal(18, 2), (R.RENG_NETO / F.TASA)
                     / ((100 - TRY_CAST(LTRIM(RTRIM(r.porc_desc)) AS decimal(18, 2))) / 100))
            END,
            CONVERT(decimal(18, 2), R.RENG_NETO / F.TASA)
        ) AS NETO_USD_SDESC,
        ISNULL(
            CASE
                WHEN TRY_CAST(LTRIM(RTRIM(r.porc_desc)) AS decimal(18, 2)) = 0
                    THEN CONVERT(decimal(18, 2), R.RENG_NETO / TB.tasa_aux)
                WHEN TRY_CAST(LTRIM(RTRIM(r.porc_desc)) AS decimal(18, 2)) = 100
                    THEN CONVERT(decimal(18, 2), ((r.prec_vta * r.total_art) / TB.tasa_aux))
                ELSE CONVERT(decimal(18, 2), (R.RENG_NETO / TB.tasa_aux)
                     / ((100 - TRY_CAST(LTRIM(RTRIM(r.porc_desc)) AS decimal(18, 2))) / 100))
            END,
            CONVERT(decimal(18, 2), R.RENG_NETO / TB.tasa_aux)
        ) AS NETO_PRL_SDESC,
        CASE R.co_art
            WHEN 'V2099999904' THEN 0
            WHEN 'V0725990853' THEN R.total_art / k.CASEPACK
            WHEN 'V0725990854' THEN R.total_art
            WHEN 'V0725990858' THEN R.total_art / k.CASEPACK
            ELSE CASE R.uni_venta
                WHEN 'UNIDAD' THEN R.total_art / k.CASEPACK
                WHEN 'MANGAS' THEN R.total_art / k.CASEPACK
                WHEN 'UND'    THEN R.total_art / k.CASEPACK
                WHEN 'POT'    THEN R.total_art / k.CASEPACK
                WHEN 'BOLSAS' THEN R.total_art / k.CASEPACK
                WHEN 'CAJAS'  THEN R.total_art
                WHEN 'CAJ'    THEN R.total_art
                WHEN '02'     THEN R.total_art
                WHEN '11'     THEN R.total_art
                WHEN '09'     THEN R.total_art / k.CASEPACK
                WHEN '12'     THEN R.total_art
                WHEN 'BOLSON' THEN R.total_art
            END
        END AS NUMERO_CAJAS1,
        k.KILOS,
        se.seg_des AS CANAL,
        x.des_tipo AS LISTA_PRECIO,
        r.nro_lote
    FROM RENG_FAC R
        LEFT JOIN FACTURA F  ON R.FACT_NUM = F.FACT_NUM
        LEFT JOIN CLIENTES CL ON F.CO_CLI = CL.CO_CLI
        LEFT JOIN ART A       ON R.CO_ART = A.CO_ART
        LEFT JOIN VENDEDOR V  ON F.CO_VEN = V.CO_VEN
        LEFT JOIN sub_alma al ON r.co_alma = al.co_sub
        LEFT JOIN tipo_cli t  ON cl.tipo = t.tip_cli AND f.anulada = 0
        LEFT JOIN EMP009_A.dbo.KEY_PR k   ON R.CO_ART = k.CODIGO_PROFIT
        LEFT JOIN EMP014_A.dbo.segmento se ON cl.co_seg = se.co_seg
        LEFT JOIN EMP014_A.dbo.tipo_cli x  ON cl.tipo = x.tip_cli
        LEFT JOIN EMP014_A.dbo.tasa_bi tb  ON f.fec_emis = tb.fecha
    WHERE f.anulada = 0
      AND F.FEC_EMIS >= (SELECT ini FROM rango)
      AND F.FEC_EMIS <  (SELECT fin FROM rango)
      AND R.FACT_NUM NOT IN (
            28599, 43838, 43839, 43840, 43841, 46167, 46168, 46169, 46170,
            46171, 46172, 46173, 46174, 46202, 45456, 57258, 57259,
            30000650, 30000649, 16144, 16145, 4776, 4777)
)
SELECT
    *,
    NETO_USD_SDESC - NETO_USD AS [Descuento Monto Dl]
FROM base;
