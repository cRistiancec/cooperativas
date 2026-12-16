"""Una sola identidad por entidad en todo lo que lee la app."""
import unittest

import pandas as pd
import pyarrow.parquet as pq

from utils import data_loader as dl

ALTERNOS = set(dl.HOMOLOGACION_NOMBRES)
UNICOS = set(dl.HOMOLOGACION_NOMBRES.values())


class HomologacionNombresTests(unittest.TestCase):
    def test_no_quedan_nombres_alternos(self):
        tablas = {
            "ranking": dl.cargar_ranking_cooperativas()["cooperativa"],
            "series": dl.cargar_series_temporales()["cooperativa"],
            "catalogo": dl.cargar_catalogo_cooperativas()["cooperativa"],
            "entidades": dl.cargar_entidades()["nombre"],
            "segmento": dl.cargar_segmento_historico()["cooperativa"],
            "indicadores": dl.cargar_indicadores()[0]["cooperativa"],
            "pyg": dl.cargar_pyg()[0]["cooperativa"],
            "balance": dl.cargar_balance_por_codigos(("1",))["cooperativa"],
        }
        for nombre, serie in tablas.items():
            with self.subTest(tabla=nombre):
                valores = set(serie.astype(str).unique())
                self.assertFalse(valores & ALTERNOS)
                self.assertTrue(UNICOS <= valores)

    def test_un_registro_por_entidad(self):
        for serie in (dl.cargar_catalogo_cooperativas()["cooperativa"], dl.cargar_entidades()["nombre"]):
            for unico in UNICOS:
                self.assertEqual(int((serie == unico).sum()), 1)

    def test_no_se_pierden_ni_se_duplican_valores(self):
        crudo = pq.read_table(dl.MASTER_DATA_DIR / "balance.parquet", columns=["fecha", "cooperativa", "valor"],
                              filters=[("codigo", "==", "1")]).to_pandas()
        app = dl.cargar_balance_por_codigos(("1",))
        self.assertEqual(len(crudo), len(app))
        self.assertAlmostEqual(crudo["valor"].sum(), app["valor"].sum(), places=0)
        self.assertFalse(app.duplicated(["fecha", "cooperativa"]).any())

    def test_funciona_con_columna_categorica(self):
        alterno, unico = next(iter(dl.HOMOLOGACION_NOMBRES.items()))
        for base in ([unico, alterno, "OTRA"], [alterno, "OTRA", "OTRA"]):
            df = dl.homologar_nombres(pd.DataFrame({"cooperativa": pd.Categorical(base)}))
            esperado = [unico if x == alterno else x for x in base]
            self.assertEqual(df["cooperativa"].tolist(), esperado)
            self.assertNotIn(alterno, df["cooperativa"].cat.categories)


if __name__ == "__main__":
    unittest.main()
