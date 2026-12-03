import unittest
import tkinter as tk
from editorial_ui import destaque


class DestaqueTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.movimento_reduzido = True
        self.root.geometry('1100x300')

    def tearDown(self):
        self.root.destroy()

    def cartao(self, **opcoes):
        box = destaque(self.root, 'Saldo restante', 'R$ 110,00', 'Perto de terminar', '#515b39', **opcoes)
        self.root.update()
        return box

    def tipos(self, box):
        return [box.type(item) for item in box.find_all()]

    def test_sem_icone_mantem_as_ondas_do_canto(self):
        box = self.cartao()
        self.assertIn('arc', self.tipos(box))
        self.assertFalse(box.find_withtag('icone'))

    def test_com_icone_desenha_so_o_icone_grande_no_canto(self):
        box = self.cartao(icone='headphones')
        self.assertNotIn('arc', self.tipos(box))
        self.assertNotIn('oval', self.tipos(box))
        icone = box.find_withtag('icone')
        self.assertEqual(len(icone), 1)
        x, y = box.coords(icone[0])
        w, h = box.winfo_width(), box.winfo_height()
        self.assertEqual((x, y), (w - 140, h - 30))
        # Grande e cortado pela borda de baixo.
        x0, y0, x1, y1 = box.bbox(icone[0])
        self.assertGreater(y1, h)
        self.assertGreater(x1 - x0, 230)
        # O valor continua por cima da decoração.
        self.assertGreater(box.find_all().index(box.find_withtag('valor')[0]), box.find_all().index(icone[0]))

    def test_compra_sem_icone_usa_o_pacote(self):
        box = self.cartao(icone='')
        self.assertEqual(box.icone, 'package')
        self.assertTrue(box.find_withtag('icone'))

    def test_icone_desconhecido_volta_para_as_ondas(self):
        box = self.cartao(icone='nao-existe')
        self.assertIsNone(box.icone)
        self.assertIn('arc', self.tipos(box))


class IconesGrandesTests(unittest.TestCase):
    def test_todo_icone_do_catalogo_tem_versao_grande(self):
        from icones_compras import catalogo, PASTA
        for icone in catalogo():
            self.assertTrue((PASTA/'png-grande'/f"{icone['id']}.png").exists(), icone['id'])


if __name__ == '__main__':
    unittest.main()
