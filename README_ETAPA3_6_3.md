# iECG Agent Local — Etapa 3.6.3: cliente REST de GitHub

Requiere etapa 3.6.2 comprobada (134 pruebas), Python 3.13 y httpx ya instalado.
Consulta metadatos públicos del repositorio oficial OpenVINO GenAI de solo lectura.
No instala dependencias nuevas ni modifica el grafo, modelo, HITL o bases de datos.
No es todavía la integración de ambos servicios con LangGraph.

## Instalación y pruebas
Extrae el ZIP directamente en C:\IA\iECG-Agent-Local manteniendo las carpetas src y tests.
Ejecuta en PowerShell desde la raíz:
    cd C:\IA\iECG-Agent-Local
    .\.venv\Scripts\python.exe -m pip check
    .\.venv\Scripts\python.exe -m unittest discover -s tests -p test_cliente_rest_iecg.py -v
Esperado: 24 tests, OK.
    .\.venv\Scripts\python.exe -m unittest discover -s tests -v
Esperado: 158 tests (134 anteriores + 24 nuevas), OK, si no agregaste otros casos.

## Conexión real
    .\.venv\Scripts\python.exe probar_rest.py --repositorio openvino_genai

Un éxito verificado produce estado REST_CONSULTA_OK, conexion_rest true,
codigo_http 200, metodo_http GET, herramienta_llamada consultar_repositorio_openvino,
resultado_verificado true. Los metadatos indican el nombre completo, página pública,
rama por defecto, privacidad, archivado y fecha de actualización recibidos de GitHub.
La cuota restante, hora, latencia y metadatos pueden variar; no hay datos de éxito prefabricados.
La evidencia se guarda en docs/evidencias/rest_prueba_<uuid>.json.

## Diseño
Endpoint fijo https://api.github.com/repos/openvinotoolkit/openvino.genai, con versión API solicitada 2026-03-10.
Solo admite el alias openvino_genai. No acepta direcciones arbitrarias, credenciales,
texto libre ni operaciones que cambien recursos. No envía solicitudes iECG, identificadores
de dispositivos, historiales, claves ni datos de SQLite. Rechaza redirecciones y no usa
variables de proxy del entorno; conserva la validación TLS predeterminada.
El tiempo total se limita a 20 s; tamaño de respuesta a 128 KiB; el resultado se limita
a campos de metadatos esperados. No persiste cuerpos de respuesta ni cabeceras crudas.
Los errores no provocan reintentos automáticos; el límite de uso del servicio es compartido
por IP para llamadas sin autenticación. Si la prueba devuelve LIMITE_API_REST no repitas
continuamente; espera a que se restablezca la cuota. Nunca desactives TLS.
El proveedor puede registrar información de conexión habitual.
Este diseño no sustituye un control de seguridad integral ni autoriza altas reales.

## Validación
24 pruebas de contrato y transporte HTTP simulado ejecutadas con Python 3.12 y httpx 0.28.1.
Pendiente verificar el servicio real y las 158 pruebas conjuntas en Windows 10/Python 3.13/httpx 0.29.0.

Referencias:
https://docs.github.com/en/rest/repos/repos?apiVersion=2026-03-10#get-a-repository
https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api
https://github.com/openvinotoolkit/openvino.genai
