@echo off
REM Cierre INVECA - genera todos los reportes del mes ANTERIOR al actual.
REM IMPORTANTE: hay que estar en la red de la empresa (VPN desconectada).

cd /d "%~dp0"

echo.
echo   ============================================
echo    CIERRE INVECA
echo    Genera los reportes del mes anterior
echo   ============================================
echo.
echo   Verifica que la VPN este DESCONECTADA y que
echo   estes en el wifi de la empresa.
echo.
pause

".venv\Scripts\python.exe" generar_cierre.py

echo.
if errorlevel 1 (
    echo   *** Algun reporte fallo. Revisa el resumen de arriba. ***
) else (
    echo   Listo. Los archivos quedaron en la carpeta "salidas".
)
echo.
pause
