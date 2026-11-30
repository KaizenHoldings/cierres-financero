-- Activaciones: cantidad de clientes distintos que le compraron a cada
-- vendedor en cada mes.
--
-- El CTE deja una fila por (anio, mes, cliente, vendedor); el DISTINCT hace
-- que un cliente que compro varias veces en el mes cuente una sola vez.
-- Luego se cuentan los clientes de cada vendedor en cada mes.
--
-- CAMBIO respecto al query original: se agrega YEAR(fecha_emision).
-- El original solo agrupaba por MONTH(fecha_emision) sobre un rango que
-- arranca en 2025, asi que juntaba junio 2025 con junio 2026 en un mismo
-- "mes 6" y contaba una sola vez a los clientes que compraron en ambos.
-- Con el anio incluido, cada mes de cada anio se cuenta por separado, que es
-- lo que muestra el Excel de Activaciones.
--
-- El SELECT ... INTO del original se elimina: no hace falta materializar una
-- tabla nueva en la base cada mes, el resultado se lee directo a memoria.
--
-- Parametros posicionales (2): fecha_desde, fecha_hasta. Rango [desde, hasta).
WITH rango AS (
    SELECT CAST(? AS date) AS ini, CAST(? AS date) AS fin
),
cliente AS (
    SELECT DISTINCT
        YEAR(fecha_emision)  AS anio,
        MONTH(fecha_emision) AS mes,
        nombre_cliente,
        nombre_vendedor
    FROM [EMP009_A].[dbo].[VENTAS_YE]
    WHERE nombre_vendedor NOT IN ('OFICINA', 'VIGIA - PRODUCTO DESCARTADO')
      AND fecha_emision >= (SELECT ini FROM rango)
      AND fecha_emision <  (SELECT fin FROM rango)
)
SELECT
    anio AS [Anio],
    mes,
    nombre_vendedor,
    COUNT(nombre_cliente) AS cantidad_cliente
FROM cliente
GROUP BY anio, mes, nombre_vendedor
ORDER BY anio, mes, nombre_vendedor;
