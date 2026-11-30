-- Valores distintos de "mes" en EMP009_A.dbo.eva, para saber en que formato
-- se guarda el periodo (numero de mes, fecha, texto AAAA-MM, etc.).
SELECT TOP 30
    mes,
    COUNT(*) AS filas
FROM EMP009_A.dbo.eva
GROUP BY mes
ORDER BY mes DESC;
