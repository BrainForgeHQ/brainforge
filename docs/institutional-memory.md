# Memoria institucional de un consejo

Studio presenta las fichas documentales del consejo local en la pestaña
**Memoria institucional**. Los originales se conservan en su ubicación.
La búsqueda admite palabras del título, temas, resumen, pregunta, archivo y
localizador. El filtro de tipo distingue propuestas, antecedentes históricos,
decisiones abiertas, criterios por conciliar, simulaciones y versiones anteriores.

## Cómo se usan los antecedentes

- La agenda y las revisiones incluyen antecedentes de la decisión, la prioridad y
  el disenso recientes. Los criterios por conciliar conservan visibilidad aunque
  no se hayan mencionado en la última reunión.
- El plan privado propone referencias y preguntas específicas por participante.
  La existencia de un documento no equivale a aprobación.
- Cada indicador puede tener términos relacionados en `council.metric_topics`.
  Las mediciones y metas son independientes de los ejemplos de los documentos.
- Al guardar un acta o predicción se archiva una selección por coincidencia
  temática, con resumen, localizador y huella de las fuentes. Es contexto sugerido,
  no un registro de qué material consultaron los participantes.
- Las simulaciones y versiones anteriores son consultables aparte. Se excluyen
  de la agenda, las intervenciones, los indicadores y la selección automática.
  No se introducen textos en modelos generativos ni se entrenan perfiles públicos.

## Incorporación y revisiones

El catálogo privado está en `.brainforge/councils/<id>/library.json`. Contiene
`council` (el mismo identificador del plan), `sources` y `records`. Cada clave
de fuente apunta a `path` relativo al directorio personal bajo Downloads o
Documents y `sha256` del archivo. No se admiten rutas enlazadas ni archivos
duplicados. Cada ficha requiere `id`, `title`, `tags`, `kind`, `summary`,
`question` y una lista `citations`. Cada cita tiene un identificador `source`,
un `locator` y un `excerpt` breve. Consulta el ejemplo ficticio en
[las pruebas](../tests/test_institution.py).

Al agregar una fuente, revisar su alcance, seleccionar los fragmentos necesarios
y documentar fecha, versión y diferencias antes de actualizar la huella.
Los originales nuevos no se incorporan por simple presencia en una carpeta.
Al abrir el consejo o generar una revisión se comprueban los archivos.
Si cambia o falta un original se retiran todas las fichas dependientes de la
vista vigente hasta nueva revisión. Las actas previas conservan su contexto.
Una coincidencia de huella acredita la versión, no la exactitud del resumen.

El acceso a Studio es local y sin autenticación adicional. Los documentos,
las fichas privadas, la estrategia y la base SQLite quedan fuera de Git.
Al hacer un respaldo incluye el directorio de configuración privado y las
fuentes. La revisión programada se procesa en Codex. No se expone la biblioteca
por la API empresarial ni MCP.
