-- ============================================================
-- FUERA DE USO. Este bloque ya NO forma parte del reporte de Ventas: las
-- notas de entrega (TIPO_DOC = 'NOTA') quedaron excluidas por decision del
-- usuario. El archivo se conserva por si hay que reincorporarlo; para eso hay
-- que volver a agregarlo al diccionario BLOQUES en src/consolidado.py.
-- ============================================================
--
-- Bloque NOTA (notas de entrega) del Consolidado.
-- Equivale a la consulta Sql.Database de la tabla "NOTA" en Power Query,
-- mas los pasos M: duplicar NETO_USD como NETO_USD_SDESC y QUITAR NUMERO_CAJAS1.
--
-- OJO: en Power Query, NUMERO_CAJAS1 se calcula y luego se elimina, por lo que
-- las notas de entrega NO aportan cajas al Consolidado. Aqui directamente no se
-- calcula, para dejar explicito ese comportamiento.
-- Granularidad: un renglon de nota de entrega.
--
-- Parametros posicionales (2): fecha_inicio, fecha_fin. Rango [inicio, fin).
WITH rango AS (
    SELECT CAST(? AS date) AS ini, CAST(? AS date) AS fin
)
SELECT DISTINCT
    'NOTA' AS TIPO_DOC,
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
    CONVERT(decimal(18, 2), (R.PREC_VTA / F.TASA)) AS PREC_USD,
    CONVERT(decimal(18, 2), R.RENG_NETO / F.TASA) AS NETO_USD,
    CONVERT(decimal(18, 2), R.RENG_NETO / tb.tasa_aux) AS NETO_PRL,
    -- paso M "Columna duplicada" + rename: NETO_USD_SDESC es copia de NETO_USD
    CONVERT(decimal(18, 2), R.RENG_NETO / F.TASA) AS NETO_USD_SDESC,
    se.seg_des AS CANAL,
    x.des_tipo AS LISTA_PRECIO,
    r.nro_lote
FROM RENG_NDE R
    LEFT JOIN NOT_ENT F   ON R.FACT_NUM = F.FACT_NUM
    LEFT JOIN CLIENTES CL ON F.CO_CLI = CL.CO_CLI
    LEFT JOIN ART A       ON R.CO_ART = A.CO_ART
    LEFT JOIN VENDEDOR V  ON F.CO_VEN = V.CO_VEN
    LEFT JOIN sub_alma al ON r.co_alma = al.co_sub
    LEFT JOIN tipo_cli t  ON cl.tipo = t.tip_cli
    LEFT JOIN EMP009_A.dbo.KEY_PR k    ON R.CO_ART = k.CODIGO_PROFIT
    LEFT JOIN EMP014_A.dbo.tasa_bi tb  ON f.fec_emis = tb.fecha
    LEFT JOIN EMP014_A.dbo.segmento se ON cl.co_seg = se.co_seg
    LEFT JOIN EMP014_A.dbo.tipo_cli x  ON cl.tipo = x.tip_cli
WHERE f.anulada = 0
  AND F.FEC_EMIS >= (SELECT ini FROM rango)
  AND F.FEC_EMIS <  (SELECT fin FROM rango)
  AND r.pendiente > 0
  AND cl.cli_des <> 'CORPORACION INVECA, C.A.';
