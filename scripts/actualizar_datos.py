# -*- coding: utf-8 -*-
"""Orquesta la actualización de datos SEPS de punta a punta (sin tocar Git).

Autor: Eco. Cristian Coronel Quezada, MBA

Códigos de salida: 0 = actualizado o ya al día · 2 = la SEPS aún no publicó un
mes nuevo · 1 = error. Debe ejecutarse desde un equipo con acceso al portal
SEPS (los servidores de GitHub no lo alcanzan; ver docs/AUTOMATIZACION.md).
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
GUAYAQUIL = timezone(timedelta(hours=-5), "America/Guayaquil")


def esta_al_dia(fecha_max: date, hoy: date) -> bool:
    """True si el último corte publicado ya cubre el mes calendario anterior."""
    return fecha_max >= hoy.replace(day=1) - timedelta(days=1)


def pasos(fecha_anterior: str, tmp: Path) -> list[tuple[str, list[str], bool]]:
    """(nombre, argumentos de python, obligatorio), en orden de ejecución."""
    panel = str(tmp / "panel_cooperativas_S1S3.parquet")
    return [
        ("Balance", ["scripts/procesar_balance_cooperativas.py"], True),
        ("Segmento desde Entidades trimestral", ["scripts/segmento_historico.py", "--actualizar-entidades"], True),
        ("Verificar segmento histórico", ["scripts/segmento_historico.py", "--verificar"], True),
        ("Agregados", ["scripts/generar_agregados.py"], True),
        ("Indicadores raw", ["scripts/procesar_indicadores.py"], True),
        ("PyG", ["scripts/procesar_pyg.py"], True),
        ("CAMEL", ["scripts/procesar_camel.py"], True),
        ("Solvencia oficial FS01", ["scripts/procesar_solvencia.py"], False),
        ("Identidad de entidades", ["scripts/generar_entidades.py"], False),
        ("Panel S1-S3", ["analytics/construir_panel.py", ".", str(tmp)], True),
        ("Índice de vulnerabilidad", ["-m", "analytics.vulnerabilidad.run_all", panel,
                                      "reports/vulnerabilidad", "master_data/panel_vulnerabilidad.parquet"], True),
        ("Optimizar Parquet", ["scripts/optimizar_parquet.py"], True),
        ("Validación de componentes", ["scripts/validar_cierre.py", "--estricto"], True),
        ("Validación de avance e historia", ["scripts/validar_actualizacion.py",
                                             "--fecha-anterior", fecha_anterior], True),
    ]


def _correr(args: list[str]) -> int:
    return subprocess.run([sys.executable, *args], cwd=RAIZ).returncode


def main() -> int:
    meta = json.loads((RAIZ / "master_data" / "metadata.json").read_text(encoding="utf-8"))
    fecha_anterior = meta["fecha_max"].split("T")[0]
    if esta_al_dia(date.fromisoformat(fecha_anterior), datetime.now(GUAYAQUIL).date()):
        print(f"Los datos ya llegan a {fecha_anterior}: nada que actualizar.")
        return 0

    codigo = _correr(["scripts/descargar_datos_seps.py"])
    if codigo == 2:
        return 2
    if codigo:
        print(f"ERROR: la descarga falló (código {codigo}).")
        return 1

    with tempfile.TemporaryDirectory(prefix="panel-seps-") as tmp:
        for nombre, args, obligatorio in pasos(fecha_anterior, Path(tmp)):
            print(f"\n===== {nombre}", flush=True)
            if nombre == "Optimizar Parquet":
                shutil.copy2(Path(tmp) / "calidad_panel.json",
                             RAIZ / "reports" / "vulnerabilidad" / "calidad_panel.json")
            if _correr(args):
                if obligatorio:
                    print(f"ERROR: falló el paso obligatorio «{nombre}».")
                    return 1
                print(f"AVISO: falló el paso opcional «{nombre}»; se continúa.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
