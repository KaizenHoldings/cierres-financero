-- Columnas de EMP009_A.dbo.KEY_PR. Se usa ya para CASEPACK y KILOS; la duda es
-- si tambien trae SubGrupo, Marca y Fruta, que hoy salen del Excel Master
-- Producto (que esta incompleto).
SELECT
    ORDINAL_POSITION,
    COLUMN_NAME,
    DATA_TYPE,
    CHARACTER_MAXIMUM_LENGTH AS largo
FROM EMP009_A.INFORMATION_SCHEMA.COLUMNS
WHERE TABLE_NAME = 'KEY_PR'
ORDER BY ORDINAL_POSITION;
