# -*- coding: utf-8 -*-
"""Pruebas del ciclo mensual 13-22 contra un remoto Git temporal (sin red)."""

import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date, datetime
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from actualizar_datos import esta_al_dia  # noqa: E402
from ciclo_mensual import Ciclo, Comandos, ErrorCiclo, GUAYAQUIL  # noqa: E402


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, text=True,
                          capture_output=True).stdout.strip()


def py(codigo):
    return [sys.executable, "-c", codigo]


PUBLICA = py(
    "import os\n"
    "for d in ('master_data', 'reports/vulnerabilidad', 'docs/cierre'): os.makedirs(d, exist_ok=True)\n"
    "open('master_data/dato.txt', 'w').write('nuevo')"
)
SIN_DATOS = py("raise SystemExit(2)")
FALLA = py("raise SystemExit(1)")
OK = py("pass")
RAMA = "release/datos-2026-12"


class AlDiaTests(unittest.TestCase):
    def test_casos(self):
        self.assertTrue(esta_al_dia(date(2026, 11, 30), date(2026, 12, 16)))
        self.assertFalse(esta_al_dia(date(2026, 10, 31), date(2026, 12, 16)))
        self.assertTrue(esta_al_dia(date(2026, 12, 31), date(2027, 1, 13)))


class CicloTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        env = {f"GIT_{q}_{c}": v for q in ("AUTHOR", "COMMITTER")
               for c, v in (("NAME", "prueba"), ("EMAIL", "prueba@example.invalid"))}
        parche = mock.patch.dict(os.environ, env)
        parche.start()
        self.addCleanup(parche.stop)
        self.remoto = self.tmp / "remoto.git"
        git(self.tmp, "init", "-q", "--bare", "-b", "principal", str(self.remoto))
        semilla = self.tmp / "semilla"
        git(self.tmp, "clone", "-q", str(self.remoto), str(semilla))
        git(semilla, "switch", "-q", "-c", "principal")
        for ruta in ("master_data/dato.txt", "reports/vulnerabilidad/r.json",
                     "docs/cierre/validacion_componentes.json"):
            (semilla / ruta).parent.mkdir(parents=True, exist_ok=True)
            (semilla / ruta).write_text("viejo")
        git(semilla, "add", ".")
        git(semilla, "commit", "-q", "-m", "inicial")
        git(semilla, "push", "-q", "origin", "principal")
        self.n = 0

    def correr(self, dia, actualizar=PUBLICA, validar=OK, probar=OK):
        self.n += 1
        copia = self.tmp / f"run{self.n}"
        git(self.tmp, "clone", "-q", str(self.remoto), str(copia))
        Ciclo(copia, datetime(2026, 12, dia, 9, tzinfo=GUAYAQUIL), "principal",
              Comandos(actualizar, validar, probar), lambda _: None).ejecutar("auto")

    def ramas(self):
        return set(git(self.remoto, "for-each-ref", "--format=%(refname:short)", "refs/heads").split())

    def publicado(self):
        return git(self.remoto, "show", "principal:master_data/dato.txt")

    def test_fuera_de_la_ventana(self):
        self.correr(12, actualizar=FALLA)
        self.assertEqual(self.ramas(), {"principal"})

    def test_dia_13_prepara_sin_publicar(self):
        self.correr(13)
        self.assertEqual(self.ramas(), {"principal", RAMA})
        self.assertEqual(self.publicado(), "viejo")

    def test_fuente_sin_publicar_no_es_error(self):
        self.correr(13, actualizar=SIN_DATOS)
        self.assertEqual(self.ramas(), {"principal"})

    def test_ventana_cerrada_sin_datos_es_error(self):
        with self.assertRaisesRegex(ErrorCiclo, "se cerro"):
            self.correr(22, actualizar=SIN_DATOS)

    def test_con_candidata_no_vuelve_a_descargar(self):
        self.correr(13)
        self.correr(14, actualizar=FALLA)
        self.assertEqual(self.publicado(), "viejo")

    def test_dia_21_no_publica(self):
        self.correr(13)
        self.correr(21)
        self.assertEqual(self.publicado(), "viejo")

    def test_dia_22_publica_y_es_idempotente(self):
        self.correr(13)
        self.correr(22, actualizar=FALLA)
        self.assertEqual(self.publicado(), "nuevo")
        sha = git(self.remoto, "rev-parse", "principal")
        self.correr(22, actualizar=FALLA)
        self.assertEqual(git(self.remoto, "rev-parse", "principal"), sha)

    def test_fallo_de_actualizacion_no_sube_nada(self):
        with self.assertRaisesRegex(ErrorCiclo, "fallo"):
            self.correr(13, actualizar=FALLA)
        self.assertEqual(self.ramas(), {"principal"})

    def test_pruebas_en_rojo_no_publican(self):
        self.correr(13)
        with self.assertRaisesRegex(ErrorCiclo, "pruebas"):
            self.correr(22, probar=FALLA)
        self.assertEqual(self.publicado(), "viejo")

    def test_validacion_en_rojo_no_publica(self):
        self.correr(13)
        with self.assertRaisesRegex(ErrorCiclo, "integridad"):
            self.correr(22, validar=FALLA)
        self.assertEqual(self.publicado(), "viejo")


if __name__ == "__main__":
    unittest.main()
