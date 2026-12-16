#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Ciclo mensual de actualizacion de datos (ventana 13-22, hora de Ecuador).

Autor: Eco. Cristian Coronel Quezada, MBA

Los datos nuevos se preparan en una rama candidata `release/datos-AAAA-MM` y
solo pasan a la rama principal el dia 22, tras repetir pruebas y validacion:

    dia 13-20  preparar   descarga, procesa, valida, prueba y sube la candidata
                          (si ya existe, no hace nada; si la fuente aun no
                          publico, reintenta al dia siguiente)
    dia 21     validar    pruebas + comparacion contra la rama principal
    dia 22     publicar   valida de nuevo e integra la candidata

Todo es idempotente: repetir una ejecucion no duplica commits ni descargas.
Nunca borra ramas ni fuerza un push.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable

# Ecuador continental: UTC-5 todo el anio, sin horario de verano.
GUAYAQUIL = timezone(timedelta(hours=-5), "America/Guayaquil")
DIA_INICIO, DIA_VALIDACION, DIA_CIERRE = 13, 21, 22
SIN_DATOS_NUEVOS = 2
RUTAS_DATOS = ("master_data", "reports/vulnerabilidad", "docs/cierre/validacion_componentes.json")


@dataclass
class Comandos:
    """Pasos propios del proyecto. Se inyectan para poder probar el ciclo."""
    actualizar: list[str]
    validar: list[str]
    probar: list[str]


def comandos_por_defecto() -> Comandos:
    py = sys.executable
    return Comandos(
        actualizar=[py, "scripts/actualizar_datos.py"],
        validar=[py, "scripts/validar_cierre.py", "--estricto"],
        probar=[py, "-m", "unittest", "discover", "-s", "tests"],
    )


class ErrorCiclo(RuntimeError):
    pass


class Ciclo:
    def __init__(self, raiz: Path, hoy: datetime, principal: str,
                 comandos: Comandos, informar: Callable[[str], None] = print):
        self.raiz, self.hoy, self.principal = raiz, hoy, principal
        self.cmd, self.informar = comandos, informar
        self.rama = f"release/datos-{hoy:%Y-%m}"

    def _git(self, *args: str, check: bool = True) -> subprocess.CompletedProcess:
        r = subprocess.run(["git", *args], cwd=self.raiz, text=True,
                           capture_output=True, encoding="utf-8")
        if check and r.returncode:
            raise ErrorCiclo(f"git {' '.join(args)}\n{r.stderr.strip()}")
        return r

    def _correr(self, comando: list[str]) -> int:
        return subprocess.run(comando, cwd=self.raiz).returncode

    def _existe_candidata(self) -> bool:
        r = self._git("ls-remote", "--exit-code", "--heads", "origin", self.rama, check=False)
        if r.returncode == 0:
            return True
        if r.returncode == 2:
            return False
        raise ErrorCiclo(f"No se pudo consultar el remoto: {r.stderr.strip()}")

    def _ya_integrada(self) -> bool:
        self._git("fetch", "origin", self.principal, self.rama)
        r = self._git("merge-base", "--is-ancestor", f"origin/{self.rama}",
                      f"origin/{self.principal}", check=False)
        return r.returncode == 0

    def fase_automatica(self) -> str:
        dia = self.hoy.day
        if not DIA_INICIO <= dia <= DIA_CIERRE:
            return "nada"
        if not self._existe_candidata():
            return "preparar"
        if self._ya_integrada():
            return "nada"
        if dia < DIA_VALIDACION:
            return "nada"
        return "validar" if dia == DIA_VALIDACION else "publicar"

    def preparar(self) -> bool:
        """Devuelve True si quedo una candidata nueva en el remoto."""
        if self._existe_candidata():
            self.informar(f"La candidata {self.rama} ya existe: no se vuelve a descargar.")
            return False
        codigo = self._correr(self.cmd.actualizar)
        if codigo == SIN_DATOS_NUEVOS:
            if self.hoy.day >= DIA_CIERRE:
                raise ErrorCiclo("La ventana 13-22 se cerro y la fuente no publico un mes nuevo.")
            self.informar("La fuente todavia no publico un mes nuevo. Se reintentara manana.")
            return False
        if codigo:
            raise ErrorCiclo(f"La actualizacion fallo (codigo {codigo}). No se subio nada.")
        if not self._git("status", "--porcelain", "--", *RUTAS_DATOS).stdout.strip():
            self.informar("Los datos ya estaban al dia. No se genera commit.")
            return False
        if self._correr(self.cmd.probar):
            raise ErrorCiclo("Las pruebas fallaron con los datos nuevos. No se subio nada.")
        self._git("switch", "-c", self.rama)
        self._git("add", "--", *RUTAS_DATOS)
        self._git("commit", "-m", f"data: candidata de actualizacion {self.hoy:%Y-%m}")
        # Sin --force: si otra ejecucion creo la rama entretanto, esta falla.
        self._git("push", "origin", f"HEAD:refs/heads/{self.rama}")
        self.informar(f"Candidata subida a {self.rama}.")
        return True

    def validar(self) -> None:
        if not self._existe_candidata():
            raise ErrorCiclo(f"No existe la candidata {self.rama}: no hay nada que validar.")
        self._git("fetch", "origin", self.principal, self.rama)
        self._git("switch", "--detach", f"origin/{self.principal}")
        # Se valida el resultado de integrar, que es lo que se publicaria.
        r = self._git("merge", "--no-edit", f"origin/{self.rama}", check=False)
        if r.returncode:
            self._git("merge", "--abort", check=False)
            raise ErrorCiclo(f"{self.rama} tiene conflictos con {self.principal}. Revisar a mano.")
        if self._correr(self.cmd.validar):
            raise ErrorCiclo("La candidata no supero la validacion de integridad.")
        if self._correr(self.cmd.probar):
            raise ErrorCiclo("La candidata no supero las pruebas.")
        self.informar(f"{self.rama} supero validacion y pruebas.")

    def publicar(self) -> None:
        self.validar()
        self._git("push", "origin", f"HEAD:refs/heads/{self.principal}")
        self.informar(f"{self.rama} integrada en {self.principal}.")

    def ejecutar(self, fase: str) -> None:
        if fase == "auto":
            fase = self.fase_automatica()
            self.informar(f"Dia {self.hoy.day} (Ecuador) -> fase: {fase}")
            if fase == "preparar":
                # Si la fuente recien publica el 22, se cierra en la misma corrida.
                if self.preparar() and self.hoy.day >= DIA_CIERRE:
                    self.publicar()
                return
        if fase == "nada":
            self.informar("Nada que hacer hoy.")
        else:
            getattr(self, fase)()


def _informar(mensaje: str) -> None:
    print(mensaje, flush=True)
    resumen = os.environ.get("GITHUB_STEP_SUMMARY")
    if resumen:
        with open(resumen, "a", encoding="utf-8") as f:
            f.write(f"- {mensaje}\n")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("fase", choices=["auto", "preparar", "validar", "publicar"])
    parser.add_argument("--rama-principal", required=True)
    args = parser.parse_args()
    ciclo = Ciclo(Path(__file__).resolve().parent.parent, datetime.now(GUAYAQUIL),
                  args.rama_principal, comandos_por_defecto(), _informar)
    try:
        ciclo.ejecutar(args.fase)
    except ErrorCiclo as exc:
        _informar(f"ERROR: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
