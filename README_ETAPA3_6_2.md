# iECG Agent Local — Etapa 3.6.2: cliente MCP remoto

Requiere etapa 3.5 instalada y comprobada (119 pruebas), Python 3.13 de 64 bits y conexión directa HTTPS.
Este paquete añade cinco archivos; no sustituye main.py, grafo, lógica HITL, modelo, inventario, memoria ni bases SQLite.
No es todavía la integración dentro del grafo de LangGraph.

## Instalación
Extrae el ZIP directamente en C:\IA\iECG-Agent-Local preservando las carpetas src y tests. No copies archivos de Python a la raíz si se encuentran en src o tests.

En PowerShell, desde la carpeta raíz:
    cd C:\IA\iECG-Agent-Local
    .\.venv\Scripts\python.exe -m pip install --dry-run -r requirements_mcp.txt
    .\.venv\Scripts\python.exe -m pip install -r requirements_mcp.txt
    .\.venv\Scripts\python.exe -m pip check

Si el dry-run indica cambios inesperados en OpenVINO, LangGraph o LangChain, o pip check informa conflictos, detente y comparte la salida; no desinstales paquetes del proyecto.

## Pruebas sin Internet
    .\.venv\Scripts\python.exe -m unittest discover -s tests -p test_cliente_mcp_iecg.py -v
Esperado: Ran 15 tests ... OK.
    .\.venv\Scripts\python.exe -m unittest discover -s tests -v
Esperado: 134 tests (119 anteriores + 15 nuevas), OK, si no agregaste otros casos.

## Prueba real, independiente del modelo y del grafo
    .\.venv\Scripts\python.exe probar_mcp.py --tema red_windows

Un éxito verificado devuelve:
- estado: MCP_CONSULTA_OK
- conexion_mcp: true
- herramienta_llamada: microsoft_docs_search
- referencias: una a cinco URLs de Microsoft Learn
- resultado_verificado: true
- modo: PRUEBA_CLIENTE_MCP_SIN_INFERENCIA

El catálogo, versión del protocolo, latencia y referencias pueden variar. Deben provenir del servidor; no se fabrican resultados de éxito.
El script guarda evidencia en docs/evidencias/mcp_prueba_<uuid>.json.
Una segunda consulta autorizada, opcional, usa --tema python_entorno.

## Errores y límites
Un error se registra con estado no exitoso y código de salida distinto de cero; no genera enlaces inventados.
MCP_RESPUESTA_SIN_ENLACES significa que hubo respuesta de la herramienta, pero no se pudieron recuperar las referencias esperadas.
ESQUEMA_MCP_INCOMPATIBLE o HERRAMIENTA_MCP_NO_DISPONIBLE indica que cambió el contrato del servidor.
ERROR_CONEXION_MCP requiere revisar salida, conectividad, certificados o proxy; este cliente usa conexión directa sin proxy del entorno y no sigue redirecciones. No desactives la verificación TLS.
No repitas las llamadas continuamente ante errores o límites de la API.

El endpoint de Microsoft Learn y la herramienta permitida son constantes del código, con SDK mcp==1.29.0. La prueba inspecciona el catálogo en cada sesión y verifica el contrato mínimo de la consulta. Solo envía dos frases técnicas públicas predefinidas; no envía solicitudes iECG, datos del dispositivo, historiales, secretos ni entradas libres. Los enlaces recuperados son datos externos no confiables: solo se registran referencias HTTPS del dominio Learn, sin parámetros, y no se ejecuta contenido ni se incorpora al modelo. El filtro es una medida específica de esta prueba, no una garantía integral de seguridad. El servicio puede registrar datos de conexión habituales.

La versión del SDK se probó con Python 3.12 y httpx 0.28.1 en el entorno de preparación. Las 15 pruebas usan dobles de prueba; una ejercita las llamadas JSON-RPC reales del SDK con transporte HTTP simulado. La consulta en línea, regresión completa y compatibilidad de dependencias en Windows con Python 3.13/httpx 0.29.0 quedan por comprobar en tu equipo.

## Referencias
- Microsoft Learn, referencia del servidor MCP: https://learn.microsoft.com/en-us/training/support/mcp-developer-reference
- Microsoft Learn, descripción del servidor MCP: https://learn.microsoft.com/en-us/training/support/mcp
- SDK de Python fijado: https://pypi.org/project/mcp/1.29.0/
