# Analizador de facturas PDF

Aplicación de escritorio para detectar saltos de numeración a partir de nombres como `001-001 3178.pdf`.

## Windows 10 y Windows 11

Para Windows de 64 bits, descomprime el ZIP y abre `AnalizadorFacturas.exe`. El ejecutable incluye Python y Tkinter.

Para ejecutar el código fuente:

1. Descomprime el ZIP en una carpeta de tu usuario.
2. Instala Python 3.11 o posterior desde [python.org](https://www.python.org/downloads/windows/). Conserva las opciones **Tcl/Tk and IDLE** y **Python Launcher**.
3. Abre PowerShell en la carpeta que contiene `main.py` y ejecuta:

   ```powershell
   py -3 main.py
   ```

Si tienes dudas sobre la instalación de Tkinter, `py -3 -m tkinter` debe abrir una ventana de prueba.

## Analizar una secuencia

1. Selecciona una carpeta, importa un TXT o elige **Pegar lista** y pega un nombre o una ruta por línea. Cada análisis usa el origen seleccionado. La lectura de carpetas incluye los archivos del nivel seleccionado. Los TXT pueden estar en UTF-8, UTF-16 o UTF-32 con BOM, o Windows-1252.
2. Indica el inicio y el fin esperados, ambos inclusivos. Cada límite vacío se deduce del menor o mayor número válido, según corresponda. Indica ambos límites si el límite manual y el automático se cruzan.
3. Haz clic en **ANALIZAR SECUENCIA**. El resumen cuenta facturas únicas dentro del rango. Las pestañas detallan los faltantes, duplicados, números fuera del rango y advertencias. Revisa las advertencias antes de usar los faltantes para confirmar ausencias.
4. Guarda un **Informe TXT** o **Informe CSV** para incluir todas las secciones. Usa **Faltantes TXT** o **Copiar faltantes** para obtener únicamente los números en orden ascendente, uno por línea.

El análisis lee el número que sigue al prefijo. El separador puede ser un espacio o un guion. Se aceptan, por ejemplo, `001-001 4827.pdf`, `001-001 4827.pdf.pdf`, `001-001 4827pdf.pdf`, `001-001 4827 pdf.pdf` y `001-001-4827`. Se toma el bloque de dígitos inmediatamente posterior al separador y se ignora el resto del nombre. Si se mezclan prefijos, el mismo número final cuenta como duplicado. Analiza cada serie por separado si sus secuencias son independientes. Las líneas vacías se omiten. La aplicación lee los nombres de los PDF y conserva los archivos originales. Si la fuente contiene cero nombres válidos, muestra las advertencias y deja el cálculo de faltantes sin determinar.

Los resultados extensos se muestran en páginas. Los informes incluyen la lista completa y el CSV usa UTF-8 con BOM y separador punto y coma. En Excel, si las columnas aparecen juntas, importa con **Datos → Desde texto/CSV** y elige punto y coma.

## Pruebas

```powershell
py -3 -m unittest discover -s tests -v
```

La suite incluye el caso desordenado entre 4479 y 4764 y comprueba los 14 faltantes exactos.

## Generar el ejecutable en Windows

En la carpeta del proyecto, ejecuta `build_windows.bat`. El script crea un entorno virtual, instala PyInstaller, ejecuta las pruebas y genera `dist\AnalizadorFacturas.exe`. La instalación de PyInstaller requiere conexión. Usa Python de la arquitectura de Windows a la que se destina el ejecutable.
