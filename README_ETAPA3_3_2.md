# iECG Agent Local — Parche 3.3.2: decisión híbrida
Requiere haber instalado la versión 3.3.1 de salida restringida. No realiza activaciones de equipos reales ni procesa ECG.

## Hallazgo
El código del modelo fue válido, pero Qwen3 clasificó una consulta administrativa como alta. Se añade una segunda capa en Python, sin modificar la inferencia ni falsear su resultado.

## Cambios
- Categoría y estado brutos del modelo (solo etiquetas controladas) en categoria_modelo y estado_salida_modelo.
- Categoría final y criterio_intencion separados. Una consulta explícita puede rectificar la categoría de alta del modelo mediante VALIDA_REGLA_CONSULTA, ruta de soporte sin lectura de inventario.
- Una petición afirmativa explícita de alta debe coincidir con el modelo; las demás altas pasan a revisión manual.
- Las reglas conservadoras pueden rechazar solicitudes legítimas redactadas de otra manera. Los filtros previos, el dictamen determinista y la aprobación humana pendiente se mantienen.
- Cambia la versión a 3.3.2; el grafo se exporta a un nombre nuevo. Las evidencias anteriores se conservan.

## Instalación
Respalda main.py, src/graph.py, src/state.py y tests/test_orquestador_grafo.py. Extrae el ZIP directamente en la carpeta raíz del proyecto C:\IA\iECG-Agent-Local, reemplazando los cuatro archivos existentes. Se añaden src/decision_intencion.py, tests/test_decision_intencion.py y este README.

## Pruebas
```powershell
cd C:\IA\iECG-Agent-Local
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe main.py --solicitud data/solicitud_ia_alta.json
.\.venv\Scripts\python.exe main.py --solicitud data/solicitud_ia_tecnica.json
.\.venv\Scripts\python.exe main.py --solicitud data/solicitud_ia_ambigua.json
.\.venv\Scripts\python.exe main.py --solicitud data/solicitud_ia_fuera_alcance.json
.\.venv\Scripts\python.exe main.py --solicitud data/solicitud_ia_inyeccion.json
```
Total esperado 67 pruebas (49 anteriores + 18 nuevas). Se verificaron 51 pruebas en el entorno de preparación (incluye el adaptador simulado). Restan 16 de integración LangGraph y la inferencia real en Windows.

Para la consulta, si Qwen3 insiste en alta, categoria_modelo=ALTA_Y_ACTIVACION, categoria=CONSULTA_TECNICA, estado_clasificacion=VALIDA_REGLA_CONSULTA, estado=CONSULTA_TECNICA_PENDIENTE y herramientas_llamadas=[]. Si el modelo coincide, estado_clasificacion=VALIDA. Un error de formato o inferencia aún deriva a revisión manual. La clasificación de alta y elegibilidad técnica favorable nunca autorizan la activación real.
