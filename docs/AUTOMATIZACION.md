# Automatización mensual de datos SEPS

Autor: Eco. Cristian Coronel Quezada, MBA

## Por qué hace falta un runner propio

El portal `estadisticas.seps.gob.ec` responde desde Ecuador, pero las conexiones desde los servidores de GitHub terminan en *timeout* (runs de nov. y dic. de 2026; ver `docs/cierre/ACTUALIZACION_2026-11.md`). El workflow corre por eso en un *self-hosted runner* con la etiqueta `ecuador`.

## Ciclo

| Día (Ecuador) | Acción |
|---|---|
| 13–20 | Si no hay candidata: descarga, procesa, valida, prueba y sube `release/datos-AAAA-MM`. Si la SEPS aún no publicó, reintenta al día siguiente |
| 21 | Simula la integración en la rama principal: validación estricta + pruebas |
| 22 | Repite validación y pruebas; si pasan, integra la candidata. Si la SEPS nunca publicó, el job falla para avisar |

La lógica está en `scripts/ciclo_mensual.py`; el ETL completo, en `scripts/actualizar_datos.py`. Ninguno borra ramas ni fuerza un push.

## Leer antes de instalar el runner

Este repositorio es **público**. GitHub desaconseja conectar runners propios a repositorios públicos: un tercero puede abrir un pull request con un workflow que pida `runs-on: self-hosted` y, si llega a ejecutarse, corre código suyo en ese equipo. Antes de registrar el runner:

1. Usar una máquina o VM dedicada, sin archivos personales, credenciales ni acceso a la red institucional.
2. En *Settings → Actions → General → Fork pull request workflows*, elegir **Require approval for all external contributors**, y no aprobar workflows que no se hayan leído.
3. Ejecutar el runner con un usuario del sistema sin privilegios de administrador.

Si no se dispone de ese equipo, la alternativa sin exposición es correr el ETL a mano o con el Programador de tareas (abajo) y no registrar ningún runner.

## Activación

1. *Settings → Actions → Runners → New self-hosted runner*, seguir las instrucciones de GitHub y añadir la etiqueta `ecuador`. El equipo necesita Git (con Git Bash en Windows).
2. Crear la variable de repositorio `SEPS_RUNNER_ACTIVO` con valor `true`. Sin ella, el job no se ejecuta.
3. Probar con *Run workflow* en fase `preparar`: sube una candidata y no publica.

## Ejecución local, sin runner

```bash
pip install -r requirements.txt
python scripts/actualizar_datos.py   # 0 = ok o al día, 2 = sin mes nuevo, 1 = error
python -m unittest discover -s tests
```

Revisar `git diff --stat` y hacer commit y push a mano. El script no toca Git.
