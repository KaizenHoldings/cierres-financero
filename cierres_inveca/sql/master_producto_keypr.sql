-- Master Producto leido desde la base, en vez del Excel "Master Producto.xlsx".
--
-- EMP009_A.dbo.KEY_PR ya se usaba en el Consolidado para CASEPACK y KILOS, y
-- ademas trae la clasificacion del producto:
--     SUB_PRODUCTO -> SubGrupo
--     FRUTA        -> Fruta
--     MARCA        -> Marca
--     FACTOR_CAJAS -> FactorCajas (poco confiable, ver src/reportes/costo.py)
--     KILOS        -> peso de UNA unidad de venta
--     GRAMAJE_TOTAL-> peso de la caja... pero a veces trae el de la unidad
--     ARTICULO     -> descripcion; termina en la presentacion (CAJA / UNIDADES /
--                     MANGAS / BOLSON). Es el campo mas confiable de los tres.
--
-- Usar esta tabla en lugar del Excel evita que el maestro se quede corto: el
-- Excel de 104 codigos dejaba 65 codigos con movimiento sin clasificar.
--
-- El DISTINCT y el MAX evitan que un codigo repetido en KEY_PR multiplique
-- renglones de venta al cruzarlo.
SELECT
    LTRIM(RTRIM(CODIGO_PROFIT)) AS Codigo,
    MAX(SUB_PRODUCTO)           AS SubGrupo,
    MAX(FRUTA)                  AS Fruta,
    MAX(MARCA)                  AS Marca,
    MAX(FACTOR_CAJAS)           AS FactorCajas,
    MAX(KILOS)                  AS Kilos,
    MAX(GRAMAJE_TOTAL)          AS GramajeTotal,
    MAX(ARTICULO)               AS Articulo
FROM EMP009_A.dbo.KEY_PR
WHERE CODIGO_PROFIT IS NOT NULL
  AND LTRIM(RTRIM(CODIGO_PROFIT)) <> ''
GROUP BY LTRIM(RTRIM(CODIGO_PROFIT));
