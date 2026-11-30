-- Universo del reporte "Clientes - Recencia y Actividad".
--
-- Trae TODOS los clientes del maestro con su LISTA_PRECIO y su CANAL:
--     LISTA_PRECIO = tipo_cli.des_tipo   (clientes.tipo   = tipo_cli.tip_cli)
--     CANAL        = segmento.seg_des     (clientes.co_seg = segmento.co_seg)
-- igual que en master_cliente.sql y en los bloques del Consolidado.
--
-- El reporte filtra despues por LISTA_PRECIO si se le pide (p.ej. solo
-- "CLIENTES ESPECIALES", los que el negocio llama "clientes tradicionales").
-- Si no se filtra, entran todos.
--
-- des_tipo y seg_des son CHAR con relleno a la derecha; se recortan aqui.
--
-- Sin parametros.
SELECT
    c.co_cli                 AS CO_CLI,
    LTRIM(RTRIM(c.rif))      AS RIF,
    LTRIM(RTRIM(c.cli_des))  AS Cliente,
    LTRIM(RTRIM(t.des_tipo)) AS LISTA_PRECIO,
    LTRIM(RTRIM(s.seg_des))  AS CANAL
FROM EMP014_A.dbo.clientes c
    LEFT JOIN EMP014_A.dbo.tipo_cli t ON c.tipo   = t.tip_cli
    LEFT JOIN EMP014_A.dbo.segmento s ON c.co_seg = s.co_seg;
