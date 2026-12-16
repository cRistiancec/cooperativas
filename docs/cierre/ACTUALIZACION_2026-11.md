# Actualización de datos — corte 2026-11-30

**Responsable:** Eco. Cristian Coronel Quezada MBA
**Fecha de ejecución:** 2026-12-15 (hora de Ecuador)
**Commits:** `35a0f82` (código) · `33dec2d` (datos) · tag `datos-2026-11`
**Corte anterior → nuevo:** 2026-09-30 → **2026-11-30** (se incorporan octubre y noviembre de 2026)

## 1. Por qué la actualización fue manual

Los runs programados #16 a #20 (15, 18, 20 y 22 de noviembre; 15 de diciembre) fallaron.
El runner de GitHub no logra conectarse a `estadisticas.seps.gob.ec` (*timeout* de conexión),
aunque el portal responde con normalidad desde Ecuador. Por eso la descarga se hizo desde un
equipo en Ecuador, con los mismos scripts del repositorio (ingesta directa desde el portal SEPS,
sin archivos externos ni manuales), y el procesamiento se corrió con el mismo commit base
(`41bcfa4`), Python 3.11 y las versiones fijadas en `actualizar_datos.yml`.

## 2. Fuentes (portal SEPS, descargadas el 2026-12-15)

| Uso | Fuente en el portal | `download_id` | Archivo | Bytes | SHA-256 |
|---|---|---|---|---|---|
| Balance | Estados Financieros Mensuales — *Bases de Datos* 2026 | 3258 | `2026_EEFF-Men.txt` (TXT, ene–nov 2026) | 24,596,904 | `2ef81882459ab0663c96db1e378cfdd148babf916cca4089fcf8d7a3b0045c5a` |
| PyG / CAMEL | Estados Financieros Mensuales — *Reportes* (boletines XLSM) 2026 | 3255 | `2026-EEFF-MEN/*_nov_2026.xlsm` | 24,841,562 | `26f4249031020c978e2757f1a19100f9559c7ce67f9b5801204ba8c9ab67384a` |
| Segmento histórico | Entidades trimestral 2025 | — | `entidades_2025.zip` | 84,225 | `ea0151d15f6d825d2b510d5b59e6d403e15f0385541db42bc65ba2b1b4edcdb4` |
| Segmento histórico | Entidades trimestral 2026 | 3380 | `entidades_2026.zip` | 67,328 | `b03f67f6e7f733b9c359a5c9e080169d40fc85fe432613be37b59303df4f3121` |
| Solvencia FS01 | Patrimonio técnico 2026 | 3250 | `2026-PAT.zip` | 461,905 | `6d3a4e242374cff0c6ff8d7ed486d6f3a22cf2a798ce7a8bebb4255323c1a115` |

El 2026-12-16 se volvieron a descargar las fuentes 3258 y 3255: eran idénticas byte a byte, así
que no había un corte posterior que procesar.

## 3. Hallazgos en la fuente y cómo se resolvieron

1. **Octubre 2026 ya no está en el boletín.** La SEPS reemplazó el ZIP de boletines por el de
   noviembre. Octubre se tomó de la *Base de Datos* mensual, que trae todos los meses del año.
2. **Boletín "Segmento 3_nov_2026" desactualizado.** Su cabecera indica "año 2026 (enero – junio)"
   y sus datos son de enero. El balance del S3 se tomó de la Base de Datos (91 cooperativas en
   noviembre). Para PyG del S3 de octubre y noviembre se usaron las cuentas 4 y 5 de la misma
   Base de Datos: donde las dos fuentes existen, coinciden al centavo (diferencia máxima 0) y los
   totales `VT_TOTAL` son la suma exacta del segmento.
3. **Entidades trimestral 2026 republicado con `;`** (antes, tabulador). El lector ahora detecta
   el separador.

## 4. Cobertura de cooperativas por segmento (sin filas VT_TOTAL)

| Mes | Conjunto | S1 | S1 Mutualista | S2 | S3 |
|---|---|---|---|---|---|
| 2026-09 | Balance / PyG / CAMEL | 44 / 44 / 44 | 4 / 4 / 4 | 66 / 66 / 66 | 91 / 91 / 92 |
| **2026-10** | Balance / PyG / CAMEL | 44 / 44 / 44 | 4 / 4 / 4 | 66 / 66 / 66 | 92 / 92 / 92 |
| **2026-11** | Balance / PyG / CAMEL | 44 / 44 / 44 | 4 / 4 / 4 | 66 / 66 / 66 | 91 / 91 / 91 |

Registros totales: balance 25,362,347 (2018-01 a 2026-11, 107 meses) · PyG 2,554,221 ·
CAMEL 645,624 (2020-01 a 2026-11, 83 meses).

## 5. Preservación del histórico

Se comparó cada par mes-segmento contra la versión anterior (número de filas y suma de valores):

- **PyG:** 312 pares históricos, 0 modificados.
- **CAMEL:** 347 pares, 1 modificado: 2026-09 S3, porque la SEPS agregó una cooperativa en su
  fuente (ESPERANZA DEL FUTURO LTDA). Los valores de las demás no cambian.
- **Balance:** 431 pares, 6 con cambio de etiqueta en 2018 (3 cooperativas con "Ñ"). El segmento
  ahora coincide con `dim_segmento_historico`, que no cambió; los montos no cambian.

## 6. Validaciones

| Control | Resultado |
|---|---|
| `scripts/validar_cierre.py --estricto` | **OK** (corte 2026-11-30) |
| `scripts/validar_actualizacion.py --fecha-anterior 2026-09-30` | **VALIDACIÓN MENSUAL OK** |
| `python -m unittest discover -s tests` | **171 pruebas OK** |
| Balance con la Base de Datos completa frente a filtrada a oct–nov | Idéntico (107 meses: filas y sumas; oct–nov fila a fila) |

Advertencias heredadas (no bloquean): pares cooperativa-mes con segmento ESTIMADO, 0.4% en
balance, 1.4% en PyG y 0.7% en CAMEL (pendiente `--rehidratar`).

## 7. Pendiente

- El runner de GitHub no llega al portal SEPS. Para que el cron vuelva a publicar solo hace falta
  un *self-hosted runner* en Ecuador; mientras tanto, cada corte se procesa como este.
- Avisar a la SEPS que el boletín del Segmento 3 de noviembre 2026 es el de enero–junio.
