-- "Consulta 1" del dashboard: cruza la meta de cada cliente (tabla eva) con
-- la cantidad de transacciones que realmente tuvo (tabla eva1).
--
-- Equivale a la consulta Sql.Database de "Consulta 1" en Power Query, mas el
-- paso de renombrar columnas: EVA -> meta, POS -> Nombre Cliente, tx -> Nro Ventas.
--
-- El original hacia "select one.*"; aqui se listan las columnas que el reporte
-- usa. Las que quedan fuera (RIF, MES, F6, F7) no las consume el visual.
--
-- Sobre la columna "eva": en la base NO existe. La tabla eva solo tiene la
-- columna EVA, que es la que se renombra a meta. "eva" es una columna
-- calculada dentro de Power BI:
--
--     eva = IF(Consulta1[Nro Ventas] >= Consulta1[meta],
--              Consulta1[meta],
--              Consulta1[Nro Ventas])
--
-- Es decir, el menor de los dos: las ventas topadas a la meta.
-- La traduccion usa ISNULL(...,0) SOLO en la comparacion, no en el resultado,
-- porque DAX compara un BLANK como 0 pero lo devuelve como BLANK. Asi, un
-- cliente sin ventas y con meta 1 evalua 0 >= 1 (falso) y devuelve NULL, que
-- es justamente por lo que en este reporte la columna sale siempre vacia.
--
-- Se calcula por fila, igual que la columna calculada de Power BI; la suma
-- por cliente/vendedor la hace despues el reporte, como el visual.
--
-- OJO: la tabla eva guarda "mes" como numero (1-12), SIN anio. Solo contiene
-- el anio en curso, asi que no se puede reprocesar un mes de un anio anterior.
--
-- Parametro posicional (1): numero de mes.
SELECT
    one.POS              AS [Nombre Cliente],
    one.nombre_vendedor  AS nombre_vendedor,
    one.EVA              AS meta,
    two.tx               AS [Nro Ventas],
    CASE
        WHEN ISNULL(two.tx, 0) >= ISNULL(one.EVA, 0) THEN one.EVA
        ELSE two.tx
    END                  AS eva
FROM EMP009_A.dbo.eva AS one
    LEFT JOIN EMP009_A.dbo.eva1 AS two
        ON one.MES = two.mes
       AND one.nombre_vendedor = two.nombre_vendedor
       AND (one.RIF = two.co_cli OR one.POS = two.nombre_cliente)
WHERE one.MES = ?;
