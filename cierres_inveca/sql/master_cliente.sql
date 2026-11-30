-- Master Cliente: vincula cada cliente con su RUTA y su ESTADO.
--
-- Traduccion literal de la consulta de la tabla "Master Cliente" de Power BI,
-- mas el paso M "Texto recortado" (Text.Trim sobre rif, cliente y vendedor),
-- que aqui se hace con LTRIM(RTRIM(...)).
--
-- OJO: la RUTA se guarda en el campo "fax" de la tabla clientes. No es un
-- error de transcripcion: asi esta en el origen.
--
-- El cruce contra el Consolidado se hace por vendedor + cliente, replicando
-- las columnas calculadas de Power BI:
--     CONSOLIDADO:     VEN_DES  & "-" & CLI_DES
--     Master Cliente:  vendedor & "-" & cliente
SELECT
    LTRIM(RTRIM(c.rif))     AS rif,
    LTRIM(RTRIM(c.cli_des)) AS cliente,
    v.cedula,
    LTRIM(RTRIM(v.ven_des)) AS vendedor,
    s.seg_des               AS canal,
    t.des_tipo              AS lista_precio,
    c.fax                   AS ruta,
    z.co_zon,
    z.zon_des               AS estado
FROM EMP014_A.dbo.clientes c
    LEFT JOIN EMP014_A.dbo.vendedor v ON c.co_ven = v.co_ven
    LEFT JOIN EMP014_A.dbo.segmento s ON c.co_seg = s.co_seg
    LEFT JOIN EMP014_A.dbo.tipo_cli t ON c.tipo = t.tip_cli
    LEFT JOIN EMP014_A.dbo.zona z     ON c.co_zon = z.co_zon;
