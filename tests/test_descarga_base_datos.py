"""Fuente del balance: 'Bases de Datos' (TXT anual con todos los meses) frente a
'Reportes' (boletines XLSM que la SEPS reemplaza cada mes)."""
import tempfile
import unittest
import zipfile
from datetime import datetime
from pathlib import Path

from scripts.descargar_datos_seps import extraer_download_id, extraer_download_id_base_datos
from scripts.seps_zip import inspeccionar_zip_seps

HTML = """
<div class="panel"><h5>Estados Financieros Mensuales</h5>
  <h4>Reportes</h4><p>Reportes que contienen los estados financieros ...</p>
  <a href="/?sdm_process_download=1&download_id=3255">2026</a>
  <a href="/?sdm_process_download=1&download_id=2776">2025</a>
  <h4>Bases de Datos:</h4><p>Estados Financieros de las entidades del Sector Financiero Popular y Solidario</p>
  <a href="/?sdm_process_download=1&download_id=3258">2026</a>
  <a href="/?sdm_process_download=1&download_id=2773">2025</a>
</div>
<div class="panel"><h5>Estados Financieros Trimestrales</h5>
  <h4>Bases de Datos:</h4><a href="/?sdm_process_download=1&download_id=3443">2026</a>
</div>
"""

CAB = "FECHA DE CORTE\tSEGMENTO\tRUC\tRAZON SOCIAL\tCUENTA\tDESCRIPCION CUENTA\tSALDO (USD)\n"
SEGS = ["SEGMENTO 1", "SEGMENTO 1 MUTUALISTA", "SEGMENTO 2", "SEGMENTO 3"]


def _zip_txt(dir_: Path, filas: list[tuple[str, str]]) -> Path:
    p = dir_ / "2026_EEFF-Men.zip"
    cuerpo = "".join(f'"{f}"\t"{s}"\t"1"\t"X"\t"1"\t"ACTIVO"\t1\n' for f, s in filas)
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("2026_EEFF-Men.txt", CAB + cuerpo)
    return p


class DescargaBaseDatosTests(unittest.TestCase):
    def test_distingue_base_de_datos_de_reportes(self):
        self.assertEqual(extraer_download_id(HTML, 2026), "3255")            # boletines
        self.assertEqual(extraer_download_id_base_datos(HTML, 2026), "3258")  # base mensual
        self.assertEqual(extraer_download_id_base_datos(HTML, 2025), "2773")
        self.assertIsNone(extraer_download_id_base_datos(HTML, 2024))

    def test_sin_seccion_base_de_datos(self):
        html = HTML.split("<h4>Bases de Datos:</h4>")[0] + "</div>"
        self.assertIsNone(extraer_download_id_base_datos(html, 2026))

    def test_inspecciona_txt_con_corte_maximo(self):
        with tempfile.TemporaryDirectory() as d:
            filas = [("2026-10-31", s) for s in SEGS] + [("2026-11-30", s) for s in SEGS]
            r = inspeccionar_zip_seps(_zip_txt(Path(d), filas))
            self.assertEqual(r.fecha_corte, datetime(2026, 11, 30))
            self.assertEqual(set(r.segmentos), set(SEGS))

    def test_txt_sin_segmento_en_el_corte_falla(self):
        with tempfile.TemporaryDirectory() as d:
            filas = [("2026-10-31", s) for s in SEGS] + [("2026-11-30", s) for s in SEGS[:3]]
            with self.assertRaisesRegex(ValueError, "SEGMENTO 3"):
                inspeccionar_zip_seps(_zip_txt(Path(d), filas))


if __name__ == "__main__":
    unittest.main()
