-- Diagnostico del costo: que codigos componen los SubGrupos donde el costo
-- calculado no coincide con el del archivo del colega, y con que FACTOR_CAJAS
-- estan marcados.
--
-- Si un producto no tiene ningun codigo con FACTOR_CAJAS = 1, el filtro de
-- "solo lotes a nivel caja" lo deja fuera o toma el codigo equivocado.
SELECT
    k.SUB_PRODUCTO,
    k.CODIGO_PROFIT,
    k.ARTICULO,
    k.UNIDAD,
    k.CASEPACK,
    k.FACTOR_CAJAS,
    k.KILOS
FROM EMP009_A.dbo.KEY_PR k
WHERE k.SUB_PRODUCTO IN (
        'MIX OBR 180GR',
        'SALSERITOS 28GR',
        'PLATANO SAL 140GR',
        'PLATANO SAL 300GR'
      )
ORDER BY k.SUB_PRODUCTO, k.FACTOR_CAJAS DESC;
