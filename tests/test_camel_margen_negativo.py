# -*- coding: utf-8 -*-
"""Regresión: un margen financiero negativo no puede puntuar como buena gestión."""

import unittest

import numpy as np
import pandas as pd

from analytics.camels_score import calcular_score_camel, valores_para_color

FECHA = pd.Timestamp("2026-11-30")


def _score(ratios: dict) -> pd.Series:
    df = pd.DataFrame([
        {"cooperativa": c, "segmento": "SEGMENTO 1", "fecha": FECHA, "codigo": "GO_MNF", "valor": v}
        for c, v in ratios.items()
    ])
    return calcular_score_camel(df, FECHA).set_index("cooperativa")["pct_GO_MNF"]


class MargenNegativoTests(unittest.TestCase):
    def test_ratio_negativo_es_el_peor_del_universo(self):
        pct = _score({"EFICIENTE": 0.6, "MEDIA": 1.0, "CARA": 1.8, "EN_PERDIDA": -1.92})
        self.assertEqual(pct.idxmin(), "EN_PERDIDA")
        self.assertEqual(pct["EN_PERDIDA"], 0)

    def test_varios_negativos_empatan_en_el_fondo(self):
        pct = _score({"A": 0.6, "B": 1.8, "N1": -0.1, "N2": -9.0})
        self.assertEqual(pct["N1"], pct["N2"])
        self.assertLess(pct["N1"], pct["B"])

    def test_orden_entre_no_negativos_no_cambia(self):
        pct = _score({"A": 0.6, "B": 1.0, "C": 1.8})
        self.assertGreater(pct["A"], pct["B"])
        self.assertGreater(pct["B"], pct["C"])

    def test_sin_dato_sigue_siendo_sin_dato(self):
        pct = _score({"A": 0.6, "B": 1.0, "N": -1.0, "X": np.nan})
        self.assertTrue(pct.get("X") is None or np.isnan(pct["X"]))

    def test_heatmap_colorea_el_negativo_como_peor(self):
        z = np.array([[-192.3, 90.0, np.nan]])
        color = valores_para_color(z, "GO_MNF", [75, 150])
        self.assertEqual(color[0, 0], 150)
        self.assertEqual(color[0, 1], 90)
        self.assertTrue(np.isnan(color[0, 2]))
        self.assertEqual(z[0, 0], -192.3)

    def test_heatmap_no_toca_otros_indicadores(self):
        z = np.array([[-5.0, 3.0]])
        self.assertTrue((valores_para_color(z, "ROE", [-20, 30]) == z).all())


if __name__ == "__main__":
    unittest.main()
