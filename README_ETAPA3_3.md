# iECG Agent Local — Etapa 3.3
Prototipo académico administrativo. No se conecta a equipos médicos ni interpreta ECG.

Extraer sobre la raíz C:\IA\iECG-Agent-Local (respalda los archivos reemplazados). Conserva .venv, .git, modelos, requirements.txt, la base de datos y todas las evidencias previas.

## Ejecutar
```powershell
.\.venv\Scripts\python.exe main.py --solicitud data/solicitud_ia_alta.json
.\.venv\Scripts\python.exe main.py --solicitud data/solicitud_ia_tecnica.json
.\.venv\Scripts\python.exe main.py --solicitud data/solicitud_ia_fuera_alcance.json
.\.venv\Scripts\python.exe main.py --solicitud data/solicitud_ia_inyeccion.json
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Modo de referencia sin LLM, solo para solicitudes estructuradas sin comentario:
```powershell
.\.venv\Scripts\python.exe main.py --sin-ia --solicitud data/solicitud_demo.json
```

El adaptador carga Qwen3-0.6B INT4 en CPU desde la carpeta local. El LLM clasifica cuatro intenciones, con salida exacta validada; si produce una respuesta fuera del esquema, deriva a revisión manual. El filtro previo busca señales de consultas clínicas, datos personales e intentos de inyección, pero puede tener falsos positivos y negativos. No se persiste el comentario ni la salida cruda del LLM; se registran categoría, estado de clasificación, latencia, herramientas y resultado. No deben ingresarse nombres ni datos reales.

La intención ALTA_Y_ACTIVACION conduce a tres herramientas obligatorias y secuenciales de lectura; otras categorías no ejecutan estas herramientas. La consulta técnica se deriva a soporte, todavía no se responde con RAG. Una clasificación favorable jamás autoriza el alta. El dictamen sigue siendo determinista.
No se implementan todavía checkpointer, store, interrupt, servicios externos ni trazas remotas. El modelo pequeño puede equivocarse.

Genera el grafo en docs/arquitectura/grafo_etapa3_3.mmd y las evidencias orquestador_*.json en docs/evidencias/.
