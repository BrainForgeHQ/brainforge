# Consejo permanente de Studio

Abre [Consejo permanente](http://127.0.0.1:8765/#council) en la máquina que ejecuta
Studio. El espacio se activa cuando el archivo privado `.brainforge/strategy.json`
tiene una sección `council`. Su `id` estable separa los historiales. El nombre
se obtiene de `name`, la zona horaria de `timezone`, las preguntas de `topics`
y las alertas de `rules`. Cada regla contiene el índice de la métrica, el
operador `under` u `over`, el límite, el título y la indicación para revisarla.

## Operación

1. Confirma las propuestas del plan con un responsable y una fecha. El día relativo
   del ejercicio no crea por sí mismo un compromiso.
2. Registra quién participó, la discusión, la decisión, el disenso y la prioridad.
   Puedes asociar un compromiso al acta. Si falla la validación se descartan ambos
   cambios. Para corregir una decisión conserva el acta y registra la rectificación.
3. Incluye una medición por indicador cuando cuentes con ella. Si este navegador
   tiene datos del tablero de 13 semanas, puedes copiar los indicadores de una
   semana al formulario antes de guardar. La copia independiente del tablero
   y los otros navegadores no se sincronizan.
4. Revisa los vencimientos. Para cerrar, bloquear o cancelar se exige una referencia
   o motivo. El consejo no valida el contenido de la evidencia. Las actualizaciones
   quedan en Memoria junto con las versiones anteriores.
5. La revisión muestra la última acta y la última de una semana previa con sus
   fechas. Los datos ausentes quedan en blanco y el cero es una medición válida.
   El informe de una semana queda congelado en Memoria. La vista actual se vuelve
   a calcular con los últimos datos.

## Programación y privacidad

La agenda de este equipo usa el viernes a las 09:00 locales. La automatización
de Codex ejecuta desde el repositorio `python3 -m brainforge.studio.council`.
Una segunda ejecución en la misma semana de lunes a domingo recupera el informe
archivado. La programación es independiente de Git. El comando solo genera
una revisión y nunca registra asistencia ni cierra compromisos.

El directorio local `.brainforge/councils/` contiene un archivo SQLite por consejo.
Conserva una copia de ese directorio y de la estrategia al trasladar el proyecto
con Studio detenido. El registro es de uso local y no se publica en Git, la API
empresarial o MCP. Quien tenga acceso al servidor local de Studio podrá consultar
y registrar actas sin autenticación adicional. El resumen del viernes se procesa
en la conversación programada de Codex. Evita poner secretos en actas y evidencias.

## Aprender de recomendaciones

En **Consejo permanente → Aprendizaje**, selecciona una recomendación del plan
o un compromiso vigente. Antes de ejecutar la prueba, fija contexto, indicador,
base y fuente, criterio mínimo o máximo inclusivo, meta y fecha de evaluación
futura. La probabilidad es opcional. Esta predicción no acepta ni cierra la tarea.

La primera lectura no vacía de un acta de la semana de evaluación (fecha elegida
y seis días siguientes) se propone como candidata. El cero cuenta. Una segunda
lectura favorable no sustituye automáticamente a la primera. Si el revisor usa
otro dato al existir una lectura diferente, debe explicar la discrepancia.

Solo incorpora a las estadísticas una recomendación aplicada con resultados
reales comparables. Documenta responsable, evidencia, efectos adversos y lección.
Los casos simulados o sin medición comparable se marcan como no comparables.
Las referencias requieren revisión humana. El sistema no verifica documentos
externos ni deduce causalidad. Una corrección exige motivo, conserva la versión
anterior y reemplaza su efecto en las estadísticas actuales. Una revisión semanal
archivada mantiene la información que tenía al emitirse.

El cambio es resultado menos base. La diferencia es resultado menos meta. Para
un máximo, un valor negativo de la diferencia implica cumplimiento. La puntuación
de Brier promedia el cuadrado de la diferencia entre la probabilidad prevista
(en escala de 0 a 1) y el cumplimiento (1 o 0) solo en predicciones con probabilidad
y resultado comparable. No es una calificación de personas.

El consejo presenta antecedentes del indicador o compromiso al diseñar otra prueba.
El plan privado recupera lecciones cuando coincide la tarea y el perfil. Los casos
con incumplimiento o efectos adversos se debaten primero. Estas señales no alteran
las fuentes públicas ni se comparten con otros consejos o con la API empresarial.
