# Cierre INVECA

Genera los 4 archivos del cierre mensual leyendo directo de SQL Server.

## Cómo se corre

1. **Desconecta la VPN** y conéctate al wifi de la empresa (el servidor
   `192.168.1.254` no responde a través de la VPN).
2. Doble clic en **`Ejecutar Cierre Ventas.bat`**.

O desde PowerShell:

```
cd "C:\Users\COORDIN\Documents\SANTIAGO\CLAUDE\CIERRES FINANCIEROS. INVECA\cierres_inveca"
.\.venv\Scripts\python.exe generar_cierre.py
```

**Sin argumentos siempre toma el mes anterior al actual.** Corriéndolo en
agosto 2026 genera julio 2026.

### Variantes

| Para | Comando |
|---|---|
| Rehacer un mes viejo | `generar_cierre.py --periodo 2026-05` |
| Un solo reporte | `generar_cierre.py --solo "TOP 10"` |
| Ambas | `generar_cierre.py --periodo 2026-05 --solo Ventas` |

Los reportes válidos para `--solo` son: `Ventas`, `Activaciones`,
`Clientes Ventas 0`, `TOP 10`.

Si un reporte falla, los demás se generan igual y al final sale un resumen.

## Qué genera

Todo queda en `salidas/AAAA-MM/`:

- `Ventas <Mes> <Año>.xlsx`
- `Activaciones <Mes> <Año>.xlsx`
- `Clientes Ventas 0. <Mes> <Año>.xlsx`
- `TOP 10. Activaciones. <Mes> <Año>.xlsx`

## Reportes que van aparte del cierre mensual

No entran en `generar_cierre.py` porque no son mensuales. Se corren igual
(sin VPN, con la venv):

| Reporte | Comando | Qué es |
|---|---|---|
| Gerente General | `generar_gerencia.py` | Histórico 2023→mes anterior. Archivo fijo `Inveca. 2023-Actualidad.xlsx`. |
| Clientes – Recencia | `generar_clientes_recencia.py` | Recencia y actividad por cliente. |

`generar_clientes_recencia.py` da una fila por cliente: RIF, nombre,
**LISTA_PRECIO**, **CANAL**, fecha de la última factura, **recencia en
días**, **venta en USD del año** y dos banderas: *Activo 6 meses* y *Activo
12 meses*. La recencia y las banderas miran **solo facturas**; el USD del año
usa el mismo `NETO_USD` que el reporte de Gerencia (factura + devoluciones +
notas) para que ambos cuadren. La fecha de corte es el fin del mes que le
pases con `--periodo` (por defecto, el mes anterior).

Sin filtro trae **todos** los clientes del maestro. Con `--lista-precio
"CLIENTES ESPECIALES"` se queda solo con los "clientes tradicionales".

Para comprobar que cuadra:

```
generar_clientes_recencia.py --validar "salidas\2026-08\Inveca. 2023-Actualidad.xlsx"
```

Compara el total de USD contra la hoja `Detalle` de ese archivo, del mismo
año (y de la misma lista de precio, si se filtró). Debe dar diferencia 0,00.

## La base de datos no se toca

El proyecto **solo consulta**. Tres candados independientes:

1. Todas las consultas viven en archivos `.sql` en `sql/`, legibles y
   auditables. No hay SQL suelto en el código.
2. `src/db.py` es el único punto de acceso a la base. Rechaza cualquier
   consulta que no empiece con `SELECT` o `WITH`, o que contenga `INSERT`,
   `UPDATE`, `DELETE`, `DROP`, `ALTER`, `TRUNCATE`, `MERGE`, `EXEC`, etc.
3. Cada conexión termina siempre en `ROLLBACK`. Nunca se hace `commit`.

Los queries originales de Activaciones y TOP 10 hacían `SELECT ... INTO`, que
creaba una tabla nueva en la base cada mes. Se eliminaron: el resultado se lee
directo a memoria. Por eso ya no hay que inventar un nombre de tabla en cada
corrida.

## Configuración

`config.yaml`:

- `ruta_master_producto` — el Excel que aporta `SubGrupo` y `Fruta` al
  reporte de Ventas. Si cambia de ubicación, se ajusta aquí.
- `activaciones_desde` — desde cuándo arrastra el histórico Activaciones.

`.env` (no se versiona) tiene las credenciales de la base.

## Limitaciones conocidas

**Clientes Ventas 0** — la tabla `EMP009_A.dbo.eva` guarda el mes como número
sin año y solo contiene el año en curso. No se puede reprocesar un mes de un
año anterior: pediría el mismo número de mes del año cargado y devolvería
datos equivocados sin dar error. El script avisa con un `WARNING` en cada
corrida. Depende además de que alguien mantenga esa tabla al día.

**Ventas / bloque NOTA** — las notas de entrega (`TIPO_DOC = 'NOTA'`) están
excluidas del reporte. No se consultan. Esto además elimina un problema que
tenía el bloque: filtraba por `pendiente > 0`, que es "pendiente hoy" y no
"pendiente en el mes", así que al reprocesar un mes viejo daba distinto que en
su momento.

**Ventas / Master Producto** — el maestro en uso (104 códigos) deja algunos
códigos con movimiento sin `SubGrupo` ni `Fruta`. El script lista cuáles en
cada corrida. Existe otra versión con 138 códigos que cubre más.

**TOP 10** — al `ROW_NUMBER` se le agregó `nombre_cliente` como desempate.
Sin eso, dos clientes con el mismo total podían intercambiar puesto entre
corridas y cambiar quién entraba al top 10.
