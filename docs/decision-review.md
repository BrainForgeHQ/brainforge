# Revisión de decisiones del board

La memoria conserva propuestas y resultados en `.brainforge/decisions/`
dentro del directorio desde el que se ejecuta el comando. Usa el mismo
directorio para consultar el historial. Los archivos contienen texto local
sin cifrar, incluidas las referencias y rutas de los participantes. Git los
ignora. Evita registrar secretos o información personal innecesaria.

## Registrar una propuesta

```sh
python3 -m brainforge.cli.main --catalog brains/jensen deliberate \
  '¿Qué comprobar antes de ampliar la infraestructura de IA para mejorar la experiencia del cliente?' \
  --include-catalog brains/bezos --signed-only --remember infraestructura
python3 -m brainforge.cli.main memory summary
python3 -m brainforge.cli.main memory review --pending
```

Solo quedan registradas las deliberaciones con síntesis revisada y al
menos dos participantes. Si alguien se abstiene, consulta `withheld`.
El identificador depende del contenido del informe. Repetir el registro
del mismo informe conserva su historial y categoría.

Para importar un informe previo de confianza, usa
`python3 -m brainforge.cli.main memory record informe.json --category infraestructura`.
El origen queda registrado como `imported`. Se valida la estructura y se
comprueba la integridad local al leer. Esto no autentica las fuentes,
la etiqueta de firma ni la procedencia de un archivo externo.

## Registrar lo que ocurrió

Usa el identificador de `memory summary` en `ID`. Registra la acción
humana una sola vez, después de tomarla. Añade observaciones únicamente
cuando tengas evidencia. Las variables del ejemplo representan datos reales
que debe proporcionar el responsable de la decisión.

```sh
python3 -m brainforge.cli.main memory show "$ID"
python3 -m brainforge.cli.main memory action "$ID" "$ACCION"
python3 -m brainforge.cli.main memory observe "$ID" "$RESULTADO" \
  --evidence "$REFERENCIA" --assess bezos/customer=inconclusive
python3 -m brainforge.cli.main memory review --pending
```

La referencia queda guardada como texto. El programa no abre el documento
ni verifica el resultado por su cuenta. Cada `--assess` es opcional y admite
`helpful`, `unhelpful` o `inconclusive`. Usa los identificadores de
`positions` y `cases` de la propuesta. Repite la opción si hay evidencia
para evaluar varios aportes. El resumen cuenta una valoración por decisión
y pareja experto/modelo mental dentro de su categoría. Prevalece la última
valoración explícita. El historial conserva las anteriores.

## Proceso del agente revisor

1. Ejecuta `memory review --pending` después de registrar propuestas,
   acciones u observaciones. Corre bajo demanda con Ollama local.
   Para otra etiqueta de modelo usa `--model`. La revisión se reutiliza
   si coinciden el modelo, las instrucciones y los datos.
2. El agente recibe las propuestas, sus fundamentos, las dudas abiertas
   y las observaciones registradas. Propone una medición y señala una
   limitación. Las preguntas originales se copian del board.
3. Consulta el evento de revisión más reciente con `memory show "$ID"`.
   Contrasta sus afirmaciones con los datos originales. Si entran datos
   mientras el agente responde, se descarta la revisión obsoleta.
4. Decide qué medir después. El agente carece de autoridad para registrar
   acciones, calificar participantes o modificar el conocimiento editorial.
   Puede usar los mismos pesos que el board, por lo que también puede
   repetir sus errores.

## Revisión de cambios al código

Pide a un agente independiente que examine el diff y ejecute
`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest -q tests/test_decisions.py`.
Trabaja con directorios temporales. Verifica que un veto impida guardar
la síntesis, que las correcciones se conserven, que las abstenciones queden
fuera de las valoraciones y que una escritura concurrente no borre datos.
Documenta el caso reproducible, corrige el defecto y repite las pruebas
antes de integrar el cambio.
