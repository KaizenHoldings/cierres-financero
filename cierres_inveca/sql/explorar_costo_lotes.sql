-- Lotes de produccion de MIX OBR 180GR: con que codigo se produjeron y cuantos
-- lotes hay de cada uno. Sirve para ver si el problema es que el producto se
-- fabrica con un codigo que no esta marcado como caja.
SELECT
    ra.co_art        AS codigo_producido,
    a.art_des        AS articulo,
    k.SUB_PRODUCTO,
    k.FACTOR_CAJAS,
    COUNT(DISTINCT ra.ajue_num) AS lotes,
    MIN(ra.feccom)   AS desde,
    MAX(ra.feccom)   AS hasta
FROM EMP014_A.DBO.reng_aju ra
    LEFT JOIN EMP014_A.DBO.art a    ON ra.co_art = a.co_art
    LEFT JOIN EMP009_A.dbo.KEY_PR k ON ra.co_art = k.CODIGO_PROFIT
WHERE ra.tipo = 'E-MODU'
  AND ra.feccom >= '2026-01-01'
GROUP BY ra.co_art, a.art_des, k.SUB_PRODUCTO, k.FACTOR_CAJAS
ORDER BY k.SUB_PRODUCTO, lotes DESC;
