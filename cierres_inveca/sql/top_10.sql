-- TOP 10: los 10 clientes que mas cajas le compraron a cada vendedor,
-- en cada mes del anio.
--
-- El original hacia esto en dos pasos: primero un SELECT ... INTO que creaba
-- una tabla nueva (top_dsdsfdfdsf, y antes otras con nombres al azar) y luego
-- una segunda consulta que la leia para armar el ranking. Aqui va todo en una
-- sola consulta con CTEs: no se crea nada en la base y no hay que inventar un
-- nombre de tabla en cada corrida.
--
-- Otros cambios respecto al original:
--
--  * El GROUP BY exterior del original agrupaba por las cuatro columnas, que
--    ya venian unicas del primer paso. Era un no-op y se elimino.
--
--  * El fecha_emision >= '01-01-2026' estaba fijo en el texto. Ahora el rango
--    llega por parametro y va desde el 1 de enero DEL ANIO DEL PERIODO hasta el
--    fin del mes del periodo. Asi el archivo sigue mostrando el acumulado del
--    anio (que es lo que se venia entregando) y ademas MONTH() nunca mezcla dos
--    anios: al llegar 2027 no hay que editar el query a mano.
--
--  * Al ROW_NUMBER se le agrego nombre_cliente como criterio de desempate.
--    Con "ORDER BY total DESC" a secas, dos clientes con el mismo total podian
--    intercambiar puesto entre una corrida y otra, y si el empate caia justo en
--    el puesto 10 cambiaba quien entraba al top. Con el desempate, dos corridas
--    del mismo mes dan siempre el mismo resultado.
--
-- Parametros posicionales (2): fecha_desde, fecha_hasta. Rango [desde, hasta).
WITH rango AS (
    SELECT CAST(? AS date) AS ini, CAST(? AS date) AS fin
),
totales AS (
    SELECT
        MONTH(fecha_emision) AS mes,
        nombre_cliente,
        ROUND(SUM(NUMERO_CAJAS1), 2) AS total,
        nombre_vendedor
    FROM [EMP009_A].[dbo].[VENTAS_YE]
    WHERE nombre_vendedor NOT IN ('OFICINA', 'VIGIA - PRODUCTO DESCARTADO')
      AND fecha_emision >= (SELECT ini FROM rango)
      AND fecha_emision <  (SELECT fin FROM rango)
    GROUP BY nombre_vendedor, MONTH(fecha_emision), nombre_cliente
),
ranking AS (
    SELECT
        mes,
        nombre_cliente,
        total,
        nombre_vendedor,
        ROW_NUMBER() OVER (
            PARTITION BY nombre_vendedor, mes
            ORDER BY total DESC, nombre_cliente
        ) AS top_10
    FROM totales
)
SELECT
    mes             AS [Mes],
    nombre_cliente  AS [Nombre_cliente],
    total           AS [Total],
    nombre_vendedor AS [Nombre_vendedor],
    top_10          AS [Top_10]
FROM ranking
WHERE top_10 <= 10
ORDER BY nombre_vendedor, mes, top_10;
