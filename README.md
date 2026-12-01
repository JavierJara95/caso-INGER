# INGER | Observabilidad, trazabilidad y optimización del agente (EP3)

## Objetivo

Tercera etapa del agente INGER: instrumentar y analizar la ejecución del notebook institucional creado en EP1/EP2, conservando **Groq API**, **LangGraph**, **FAISS**, memoria **SQLite**, persistencia en **Google Drive** y trazas **LangSmith**. Toda la demostración emplea **datos ficticios**. No existe integración con expedientes clínicos reales.

Este desarrollo se basa en el notebook `INGER_Centro_Gestion_Inteligente_v4.ipynb` del repositorio original `JavierJara95/caso-INGER`. El notebook EP3 conserva su arquitectura, sus ocho escenarios y controles de acceso, y añade observabilidad y análisis.

## Archivos

| Archivo | Propósito |
|---|---|
| `INGER_Centro_Gestion_Inteligente_EP3.ipynb` | Notebook completo Colab: agente original + observabilidad + dashboard + informe técnico con métricas obtenidas en esa ejecución |
| `observabilidad_inger.py` | Funciones de instrumentación y métricas, incluidas también dentro del notebook |
| `dashboard_inger.py` | Dashboard Streamlit alternativo para CSV/JSON de métricas |
| `tests/test_observabilidad.py` | Pruebas locales sin claves externas |
| `INFORME_EP3_INGER_5P.docx` | Documento técnico de estructura final, pendiente de incorporar resultados reales tras ejecutar Colab |
| `VISTA_PREVIA_Dashboard_EP3_NO_REAL.png` | Vista de diseño con datos sintéticos, **no es evidencia de la ejecución real** |

## Ejecución Colab sin subir bases ni proyecto

1. Abra `INGER_Centro_Gestion_Inteligente_EP3.ipynb` en Colab; este archivo contiene el código completo.
2. En **Secretos**, permita al notebook acceder a `GROQ_API_KEY` y `LANGSMITH_API_KEY`. Si aplica, agregue `GROQ_MODEL` y `LANGSMITH_PROJECT` como secretos opcionales.
3. Seleccione **Entorno de ejecución → Ejecutar todas**. Colab puede pedir autorización para montar Drive; esa autorización de Google no se puede omitir mediante código.
4. El notebook crea/reutiliza únicamente bases ficticias bajo `Mi unidad/INGER_Gestion_Inteligente/datos/` y guarda los artefactos en `reportes/observabilidad_ep3/`.
5. El lote hace 8 escenarios base y 6 repeticiones de lectura (consistencia); ejecuta 4 pruebas deterministas de seguridad y consulta el estado de las trazas en LangSmith.
6. Revise el **control final**: ocho escenarios correctos, trazas LangSmith verificadas, dashboard, logs, métricas e informe exportados. Si falla una condición, el notebook lo informa y conserva los artefactos para diagnóstico.
7. Descargue desde Drive `Informe_EP3_INGER_Ejecucion_Real.docx`, `dashboard_ep3.html`, `metricas.csv`, `eventos.jsonl`, `analisis_y_mejoras.json`, `estado_validacion_ep3.json` y las capturas pertinentes del dashboard y LangSmith.
8. Antes de entregar, **revise y valide los resultados**, sustituya las capturas ilustrativas del informe plantilla por capturas reales, añada referencias y reflexiones personales y compruebe que el Word final tenga como máximo 5 páginas.

**No copie las claves en GitHub, CSV, capturas, celdas de código o logs.** El filtro determinista de ataques bloquea solicitudes evidentes de secretos/PII/instrucciones, pero es solo defensa complementaria, no certificación para producción.

## Métricas y definiciones (IE1–IE2)

- **Exactitud funcional (%):** escenarios base aprobados / 8, usando aserciones explícitas sobre hechos y rutas esperadas (no mide exactitud clínica).
- **Precisión de fuentes (%):** fuentes citadas que pertenecen a la evidencia recuperada / total de fuentes citadas. Como el renderizado las valida, debe complementarse con **precisión y cobertura contra referencias independientes** para determinados casos ficticios.
- **Consistencia estructural (%):** coincidencia de ruta, intención, tareas, fuentes y permisos entre repetición y referencia base, ignorando diferencias de texto natural. Se repiten tres consultas de lectura dos veces.
- **Frecuencia de errores (%):** ejecuciones no conformes / total. Distingue fallos del agente, no errores clínicos.
- **Latencia:** tiempos de extremo a extremo con `time.perf_counter()`, estadísticos p50/p95.
- **CPU y memoria RSS:** tiempo de CPU por consulta y variación de memoria del proceso con `psutil`. No equivalen al consumo de GPU/servidores de Groq.
- **Tokens:** consumo reportado por callback LangChain si el proveedor entrega metadatos. Si falta, se muestra `N/D`, nunca cero artificial.
- **Spans y logs:** inicio/fin por nodo y llamada al modelo, ejecución, estado, duración, error tipificado, tokenización cuando disponible. `eventos.jsonl` no contiene textos de consulta, respuesta ni secretos.

Las cifras **de pruebas locales** validan la instrumentación, pero **no** prueban latencia ni exactitud del servicio Groq. La validación remota requiere ejecutar Colab con las claves habilitadas.

## Dashboard (IE4)

El notebook muestra gráficos interactivos con Plotly y exporta `dashboard_ep3.html`. Alternativamente, ejecute en un equipo Python:

```bash
python -m pip install streamlit pandas plotly
export INGER_OBS_DIR="/ruta/a/observabilidad_ep3"    # PowerShell: $env:INGER_OBS_DIR='C:\ruta\...'
streamlit run dashboard_inger.py
```

El dashboard no se llena con números inventados. En ausencia de telemetría muestra una instrucción para ejecutar Colab. Un PNG de vista previa está expresamente rotulado como ejemplo sintético.

## Pruebas y logs (IE3)

```bash
python -m pip install pytest psutil
python -m pytest -q tests/test_observabilidad.py
```

Las pruebas verifican percentiles, precisión de citas, oráculo de escenarios, consistencia, registros de error sin fuga de texto y filtros de seguridad. La ejecución en Colab deberá añadir los resultados del banco de pruebas en línea y las trazas de LangSmith para la entrega.

## Seguridad (IE8)

- Solo casos `CASO-NNN`, sin RUT/nombres ni otros identificadores.
- Roles de lectura/escritura heredados del agente original; ninguna acción puede modificar registros de pacientes.
- Bloqueo preventivo de solicitudes de secretos y datos identificables; documentos recuperados se tratan como datos no confiables.
- Límites de tareas y alcance de contexto; abstención si no existe evidencia.
- Logs sin contenido sensible, secretos Colab y almacenamiento de prueba en Drive. Para uso hospitalario real se requieren evaluación legal, controles de acceso efectivos, cifrado, acuerdos de procesamiento, revisión de privacidad y autorización institucional.

## Mejoras (IE6–IE7)

El análisis real genera `analisis_y_mejoras.json` con patrones y recomendaciones condicionadas: depurar errores, mejorar recuperación si baja la precisión, reducir llamadas si p95 supera el umbral **exploratorio** de 15 s, establecer observabilidad de tokens si está disponible y ampliar el conjunto de evaluación. No se declara optimización observada antes de medir.


## Referencias

- Duoc UC. (2025). *Evaluación Parcial N°3: Implementación de Observabilidad* [pauta de evaluación].
- LangChain. (s. f.). *LangSmith Observability*. https://docs.langchain.com/langsmith/observability
- Groq. (s. f.). *Groq Documentation*. https://console.groq.com/docs/overview
- OWASP. (2025). *Top 10 for LLM Applications*. https://genai.owasp.org/llm-top-10/
