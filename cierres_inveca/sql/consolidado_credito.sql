-- Bloque CREDITO del Consolidado (notas de credito/debito, giros y otros).
-- Equivale a la consulta Sql.Database de la tabla "CREDITO" en Power Query,
-- mas los pasos M: renombrar NRO_DOC -> FACT_NUM y reemplazar 'DEVO' -> 'DEVC'
-- (el reemplazo ya viene aplicado abajo, para no chocar con el bloque DEVO real).
--
-- Granularidad: un DOCUMENTO de cuentas por cobrar, NO un renglon de articulo.
-- Por eso CO_ART, co_alma y des_sub van vacios y total_art / PREC_VTA en 0.
--
-- OJO: este bloque trae MTO_BRU (columna que no existe en los otros 3 bloques)
--      en lugar de RENG_NETO. DEVC y DESC van en negativo; GIRO y OTRO en positivo.
--
-- DIFERENCIA respecto al Power Query original: al final se excluyen las notas
-- de diferencial cambiario (ver el filtro al pie del archivo).

-- Parametros posicionales (2): fecha_inicio, fecha_fin. Rango [inicio, fin).
-- El CTE "rango" es visible para las 4 ramas del UNION, por eso la consulta
-- completa usa solo 2 parametros y no 8.
-- El filtro original FEC_EMIS > '2021-01-01' queda sustituido por este rango,
-- que siempre es mas estrecho.
WITH rango AS (
    SELECT CAST(? AS date) AS ini, CAST(? AS date) AS fin
),
-- Las 4 ramas van dentro del CTE "credito" para poder aplicar el filtro de
-- diferencial cambiario una sola vez al final, en vez de repetirlo 4 veces.
credito AS (

-- 1) DEVC: notas de credito/debito cuya observacion menciona devolucion.
SELECT DISTINCT
    'DEVC' AS TIPO_DOC,
    D.NRO_DOC AS FACT_NUM,
    D.FEC_EMIS,
    D.FEC_VENC,
    D.CO_CLI,
    CL.CLI_DES,
    CL.RIF,
    CL.TIPO,
    D.CO_VEN,
    V.VEN_DES,
    se.seg_des AS CANAL,
    t.des_tipo AS LISTA_PRECIO,
    '' AS CO_ART,
    d.observa AS ART_DES,
    0 AS total_art,
    '' AS co_alma,
    '' AS des_sub,
    0 AS PREC_VTA,
    D.MONTO_BRU * -1 AS MTO_BRU,
    D.TASA,
    0 AS PREC_USD,
    CONVERT(decimal(18, 2), (d.monto_bru / D.TASA) * -1) AS NETO_USD,
    CONVERT(decimal(18, 2), d.monto_bru / tb.tasa_aux * -1) AS NETO_PRL
FROM DOCUM_CC D
    LEFT JOIN CLIENTES CL ON D.CO_CLI = CL.CO_CLI
    LEFT JOIN VENDEDOR V  ON D.CO_VEN = V.CO_VEN
    LEFT JOIN tipo_cli t  ON CL.tipo = t.tip_cli
    LEFT JOIN EMP014_A.dbo.segmento se ON CL.co_seg = se.co_seg
    LEFT JOIN EMP014_A.dbo.tasa_bi tb  ON D.fec_emis = tb.fecha
WHERE d.anulado = 0
  AND tipo_doc IN ('N/CR', 'N/DB')
  AND (d.observa LIKE '%devol%' OR d.observa LIKE '%DEVUELTO%')
  AND D.FEC_EMIS >= (SELECT ini FROM rango)
  AND D.FEC_EMIS <  (SELECT fin FROM rango)

UNION

-- 2) DESC: notas de credito/debito de descuentos comerciales.
SELECT DISTINCT
    'DESC' AS TIPO_DOC,
    D.NRO_DOC AS FACT_NUM,
    D.FEC_EMIS,
    D.FEC_VENC,
    D.CO_CLI,
    CL.CLI_DES,
    CL.RIF,
    CL.TIPO,
    D.CO_VEN,
    V.VEN_DES,
    se.seg_des AS CANAL,
    t.des_tipo AS LISTA_PRECIO,
    '' AS CO_ART,
    d.observa AS ART_DES,
    0 AS total_art,
    '' AS co_alma,
    '' AS des_sub,
    0 AS PREC_VTA,
    D.MONTO_BRU * -1 AS MTO_BRU,
    D.TASA,
    0 AS PREC_USD,
    CONVERT(decimal(18, 2), (d.monto_bru / D.TASA) * -1) AS NETO_USD,
    CONVERT(decimal(18, 2), d.monto_bru / tb.tasa_aux * -1) AS NETO_PRL
FROM DOCUM_CC D
    LEFT JOIN CLIENTES CL ON D.CO_CLI = CL.CO_CLI
    LEFT JOIN VENDEDOR V  ON D.CO_VEN = V.CO_VEN
    LEFT JOIN tipo_cli t  ON CL.tipo = t.tip_cli
    LEFT JOIN EMP014_A.dbo.segmento se ON CL.co_seg = se.co_seg
    LEFT JOIN EMP014_A.dbo.tasa_bi tb  ON D.fec_emis = tb.fecha
WHERE d.anulado = 0
  AND D.FEC_EMIS >= (SELECT ini FROM rango)
  AND D.FEC_EMIS <  (SELECT fin FROM rango)
  AND tipo_doc IN ('N/CR', 'N/DB')
  AND (d.observa NOT LIKE '%devol%' AND d.observa NOT LIKE '%DEVUELTO%')
  AND (d.observa LIKE '%DESC%'
       OR d.observa LIKE '%DPP%'
       OR d.observa LIKE '%SELL OUT%'
       OR d.observa LIKE 'N/C%'
       OR d.observa LIKE 'DCTO%'
       OR d.observa LIKE 'CENDIS%'
       OR d.observa LIKE 'DPC%'
       OR d.observa LIKE 'DPSP%'
       OR d.observa LIKE 'DSCTO%'
       OR d.observa LIKE 'DOC%')

UNION

-- 3) GIRO: documentos tipo GIRO que no son devolucion ni descuento.
SELECT DISTINCT
    'GIRO' AS TIPO_DOC,
    D.NRO_DOC AS FACT_NUM,
    D.FEC_EMIS,
    D.FEC_VENC,
    D.CO_CLI,
    CL.CLI_DES,
    CL.RIF,
    CL.TIPO,
    D.CO_VEN,
    V.VEN_DES,
    se.seg_des AS CANAL,
    t.des_tipo AS LISTA_PRECIO,
    '' AS CO_ART,
    d.observa AS ART_DES,
    0 AS total_art,
    '' AS co_alma,
    '' AS des_sub,
    0 AS PREC_VTA,
    D.MONTO_BRU AS MTO_BRU,
    D.TASA,
    0 AS PREC_USD,
    CONVERT(decimal(18, 2),
        (CASE
            WHEN tipo_doc = 'N/CR' THEN (d.monto_bru / D.TASA) * -1
            WHEN tipo_doc = 'N/DB' THEN (d.monto_bru / D.TASA)
            ELSE (d.monto_bru / D.TASA)
        END)
    ) AS NETO_USD,
    CONVERT(decimal(18, 2),
        (CASE
            WHEN tipo_doc = 'N/CR' THEN (d.monto_bru / tb.tasa_aux) * -1
            WHEN tipo_doc = 'N/DB' THEN (d.monto_bru / tb.tasa_aux)
            ELSE (d.monto_bru / tb.tasa_aux)
        END)
    ) AS NETO_PRL
FROM DOCUM_CC D
    LEFT JOIN CLIENTES CL ON D.CO_CLI = CL.CO_CLI
    LEFT JOIN VENDEDOR V  ON D.CO_VEN = V.CO_VEN
    LEFT JOIN tipo_cli t  ON CL.tipo = t.tip_cli
    LEFT JOIN EMP014_A.dbo.segmento se ON CL.co_seg = se.co_seg
    LEFT JOIN EMP014_A.dbo.tasa_bi tb  ON D.fec_emis = tb.fecha
WHERE d.anulado = 0
  AND D.tipo_doc IN ('GIRO')
  AND (d.observa NOT LIKE '%devol%' AND d.observa NOT LIKE '%DEVUELTO%')
  AND (d.observa NOT LIKE '%DESC%'
       AND d.observa NOT LIKE '%DPP%'
       AND d.observa NOT LIKE '%SELL OUT%'
       AND d.observa NOT LIKE 'N/C%'
       AND d.observa NOT LIKE 'DCTO%'
       AND d.observa NOT LIKE 'CENDIS%'
       AND d.observa NOT LIKE 'DPC%'
       AND d.observa NOT LIKE 'DPSP%'
       AND d.observa NOT LIKE 'DSCTO%'
       AND d.observa NOT LIKE 'DOC%')
  AND D.FEC_EMIS >= (SELECT ini FROM rango)
  AND D.FEC_EMIS <  (SELECT fin FROM rango)
  AND CL.CLI_DES <> 'CORPORACION INVECA, C.A.'

UNION

-- 4) OTRO: notas de credito/debito que no caen en ninguna categoria anterior.
SELECT DISTINCT
    'OTRO' AS TIPO_DOC,
    D.NRO_DOC AS FACT_NUM,
    D.FEC_EMIS,
    D.FEC_VENC,
    D.CO_CLI,
    CL.CLI_DES,
    CL.RIF,
    CL.TIPO,
    D.CO_VEN,
    V.VEN_DES,
    se.seg_des AS CANAL,
    t.des_tipo AS LISTA_PRECIO,
    '' AS CO_ART,
    d.observa AS ART_DES,
    0 AS total_art,
    '' AS co_alma,
    '' AS des_sub,
    0 AS PREC_VTA,
    D.MONTO_BRU AS MTO_BRU,
    D.TASA,
    0 AS PREC_USD,
    CONVERT(decimal(18, 2),
        (CASE
            WHEN tipo_doc = 'N/CR' THEN (d.monto_bru / D.TASA) * -1
            WHEN tipo_doc = 'N/DB' THEN (d.monto_bru / D.TASA)
            ELSE (d.monto_bru / D.TASA)
        END)
    ) AS NETO_USD,
    CONVERT(decimal(18, 2),
        (CASE
            WHEN tipo_doc = 'N/CR' THEN (d.monto_bru / tb.tasa_aux) * -1
            WHEN tipo_doc = 'N/DB' THEN (d.monto_bru / tb.tasa_aux)
            ELSE (d.monto_bru / tb.tasa_aux)
        END)
    ) AS NETO_PRL
FROM DOCUM_CC D
    LEFT JOIN CLIENTES CL ON D.CO_CLI = CL.CO_CLI
    LEFT JOIN VENDEDOR V  ON D.CO_VEN = V.CO_VEN
    LEFT JOIN tipo_cli t  ON CL.tipo = t.tip_cli
    LEFT JOIN EMP014_A.dbo.segmento se ON CL.co_seg = se.co_seg
    LEFT JOIN EMP014_A.dbo.tasa_bi tb  ON D.fec_emis = tb.fecha
WHERE d.anulado = 0
  AND D.tipo_doc IN ('N/CR', 'N/DB')
  AND (d.observa NOT LIKE '%devol%' AND d.observa NOT LIKE '%DEVUELTO%')
  AND (d.observa NOT LIKE '%DESC%'
       AND d.observa NOT LIKE '%DPP%'
       AND d.observa NOT LIKE '%SELL OUT%'
       AND d.observa NOT LIKE 'N/C%'
       AND d.observa NOT LIKE 'DCTO%'
       AND d.observa NOT LIKE 'CENDIS%'
       AND d.observa NOT LIKE 'DPC%'
       AND d.observa NOT LIKE 'DPSP%'
       AND d.observa NOT LIKE 'DSCTO%'
       AND d.observa NOT LIKE 'DOC%')
  AND D.FEC_EMIS >= (SELECT ini FROM rango)
  AND D.FEC_EMIS <  (SELECT fin FROM rango)
  AND CL.CLI_DES <> 'CORPORACION INVECA, C.A.'

)
-- Se excluyen las notas de diferencial cambiario. Cubre las dos variantes que
-- existen en observa: "Diferencial Cambiario (US$ a NNN bolivar digital)", que
-- viene con TASA = 1 y por eso convierte bolivares a dolares 1:1, e
-- "DIFERENCIAL CAMBIARIO - FACT NNNNN", que si trae la tasa correcta.
-- Se usa UPPER() para no depender de que la intercalacion de la base sea
-- insensible a mayusculas, y se conservan los ART_DES nulos (un NOT LIKE
-- contra NULL da desconocido y descartaria esas filas en silencio).
SELECT *
FROM credito
WHERE ART_DES IS NULL
   OR UPPER(ART_DES) NOT LIKE '%DIFERENCIAL CAM%';
