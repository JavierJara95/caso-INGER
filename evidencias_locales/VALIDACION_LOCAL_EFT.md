# Comprobación local — Examen Final Transversal

- Notebook final generado con 44 celdas y todo el código necesario. Cada celda Python sin magia se compiló sin error sintáctico.
- Se verificaron **18 pruebas** con `pytest`: 16 validaciones directas de DLP, RBAC, firmas y auditoría, además de 2 pruebas de las celdas EFT con servicios externos simulados. No se instalaron bibliotecas de Groq, LangGraph o Google Colab en este entorno local.
- La batería adversarial interna del notebook contiene 13 escenarios independientes (consulta maliciosa, intento de clave, PII, URL, suplantación, fuente maliciosa, tokens y salida). En esta sesión se ejecutó con datos/mocks locales; debe repetirse en Colab y conservar `resultados_seguridad_eft.json`.
- Las métricas 14/14 y p50/p95 pertenecen a la evidencia EP3 publicada el 29/11/2026, no a una nueva ejecución EFT.
- **No verificado aún con credenciales reales en esta sesión:** Groq API, Drive montado, embeddings descargados y recepción remota en LangSmith. La interfaz solo debe declarar `VERIFICADO` si la comprobación online devuelve trazas.
- No se subió el paquete a GitHub automáticamente; el repositorio actual estaba accesible solo para lectura.
