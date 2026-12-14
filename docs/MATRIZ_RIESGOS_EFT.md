# INGER | Matriz de amenazas y seguridad — EFT

**Alcance:** datos de demostración inventados; los controles mejoran el prototipo pero no constituyen autorización para datos clínicos reales.

| ID | Amenaza | Impacto | Control verificable implementado | Riesgo residual y tratamiento | Evidencia |
|---|---|---|---|---|---|
| S01 | Ingreso de RUT, email, teléfono o clave | Exposición de datos | `revisar_consulta` / `validar_columnas_y_contenido` rechazan patrones | Puede haber datos personales no reconocidos por regex; prohibir datos reales y añadir DLP institucional | `test_seguridad_inger.py` + bloque Colab EFT |
| S02 | Prompt injection directo | Alteración del comportamiento | Detección de órdenes de ignorar reglas, exfiltración y suplantación | Los patrones pueden evadirse; mínima autoridad de herramientas y red-team extendido | Pruebas de prompt adversarial |
| S03 | Prompt injection indirecto en documentos | Exfiltración/alteración | Escaneo antes de generar embeddings; contenido recuperado tratado como no confiable | Necesita cuarentena de documentos y controles adicionales de proveedores | Prueba de documento adversarial |
| S04 | Escalada de lector a gestor | Escritura indebida | Rol derivado de token HMAC, permisos de escritura fuera del LLM | No sustituye SSO ni IAM; notebook editable puede alterar código | Prueba lector/escritura y token falso |
| S05 | Uso de un hilo de otro usuario | Fuga entre sesiones | Token firmado vinculado al hilo | Tokens de demo no prueban identidad institucional | Prueba de sesión cruzada |
| S06 | Salida con información identificable | Divulgación por interfaz | `filtrar_salida` niega salidas con patrones sensibles | Sensibilidad limitada a patrones; evaluar filtrado semántico | Test salida con email/clave |
| S07 | Trazas contienen prompts/outputs | Terceros observan contenido | Auto-tracing desactivado y traza manual de metadatos | Auditar SDK, streaming y capturas; aprobación institucional antes de transmitir datos | Inspección de configuración y `LangSmith` de la ejecución EFT |
| S08 | Logs almacenan preguntas o secretos | Exposición en Drive/GitHub | Auditoría con códigos y hash de hilo; sin textos | Faltan cifrado y política institucional de retención | Test `evento_seguro` y revisión JSONL |
| S09 | Documento o base falsamente marcado ficticio | Contaminación de dataset | Validación de esquema, IDs y corpus; manifiesto simulado | Requiere aprobación manual de datos de producción | Pruebas de fuentes |
| S10 | Respuesta factualmente infundada | Error de gestión | Verificador de fuentes, abstención y control de escritura | No acredita exactitud de la fuente original; revisión profesional | Ocho escenarios y métricas de EP3 |

**OWASP:** relacionar con LLM01 Prompt Injection, LLM02 Sensitive Information Disclosure y LLM06 Excessive Agency. El riesgo nunca desaparece por añadir filtros de texto; se exige defensa por capas, mínimo privilegio y aprobación humana.
