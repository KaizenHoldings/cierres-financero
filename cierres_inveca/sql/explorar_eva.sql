-- Inspeccion (solo lectura) del esquema de EMP009_A.dbo.eva y eva1.
-- Sirve para saber que columnas existen realmente y de que tipo es "mes",
-- antes de escribir el reporte "Clientes Ventas 0".
SELECT
    TABLE_NAME,
    ORDINAL_POSITION,
    COLUMN_NAME,
    DATA_TYPE,
    CHARACTER_MAXIMUM_LENGTH AS largo,
    IS_NULLABLE
FROM EMP009_A.INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_NAME IN ('eva', 'eva1')
ORDER BY TABLE_NAME, ORDINAL_POSITION;
