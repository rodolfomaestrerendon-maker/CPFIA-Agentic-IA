# iECG Agent Local - Corrección 3.3.1
Parche incremental de la etapa 3.3. Reemplaza únicamente src/clasificacion.py y src/orquestador.py, añade ocho pruebas y este documento. No modifica el grafo, el inventario, los datos ni los bloqueos de seguridad.

## Motivo
En dos ejecuciones reales del caso de alta, Qwen3 produjo una salida que el analizador de etiquetas rechazó. El flujo quedó en REVISION_MANUAL y no ejecutó herramientas. No se conoce el contenido exacto de dicha salida porque no se almacena.

## Cambio
El modelo devuelve un código 1, 2, 3 o 4 con StructuredOutputConfig(regex="[1-4]") de OpenVINO GenAI. Python traduce el código a la categoría original. La restricción asegura el formato cuando opera correctamente, pero no garantiza clasificación semántica correcta. Cualquier fallo sigue derivando a revisión manual. No se autoriza ninguna activación real.

## Instalación
Respaldar ambos archivos .py originales y extraer este ZIP sobre C:\IA\iECG-Agent-Local, conservando todos los archivos anteriores salvo esos dos reemplazos.

## Verificación
Desde PowerShell:
```powershell
cd C:\IA\iECG-Agent-Local
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe main.py --solicitud data/solicitud_ia_alta.json
```
Resultado objetivo: categoría ALTA_Y_ACTIVACION, clasificación VALIDA, las tres herramientas de lectura, elegible_tecnica true, elegible_alta false y estado PENDIENTE_APROBACION.

Si ERROR_MODELO, ejecutar el diagnóstico con texto sintético:
```powershell
.\.venv\Scripts\python.exe -c "from src.orquestador import OrquestadorLocal; a=OrquestadorLocal(); print(a('Solicito registrar mi dispositivo iECG.')); print('Tipo de error:', a.ultimo_error_tipo)"
```

La inferencia real debe comprobarse en el equipo Windows. Las ocho nuevas pruebas utilizan un adaptador simulado, no Qwen3 real. Mantener las evidencias anteriores para demostrar el comportamiento antes de la corrección.

Referencia técnica: https://openvinotoolkit.github.io/openvino.genai/docs/guides/structured-output/
