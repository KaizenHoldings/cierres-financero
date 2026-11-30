-- Busca de donde salen RUTA y ESTADO del reporte del Gerente General.
-- Lista las columnas de CLIENTES y de cualquier tabla cuyo nombre sugiera
-- rutas, zonas o estados. Solo lectura.
SELECT
    c.TABLE_NAME,
    c.ORDINAL_POSITION,
    c.COLUMN_NAME,
    c.DATA_TYPE,
    c.CHARACTER_MAXIMUM_LENGTH AS largo
FROM EMP014_A.INFORMATION_SCHEMA.COLUMNS c
WHERE c.TABLE_NAME = 'CLIENTES'
   OR c.TABLE_NAME LIKE '%ruta%'
   OR c.TABLE_NAME LIKE '%zona%'
   OR c.TABLE_NAME LIKE '%estado%'
   OR c.TABLE_NAME LIKE '%region%'
ORDER BY c.TABLE_NAME, c.ORDINAL_POSITION;
