"""Bordas lisas: a curva tem meios-tons, o miolo é reto e as imagens não se acumulam."""
import unittest
import tkinter as tk
from formas import bitmap, cantos, disco, forma, mascara, repintar


class FormasTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.canvas = tk.Canvas(self.root, width=600, height=200, bg='#222222')
        self.canvas.pack()

    def tearDown(self):
        self.root.destroy()

    def test_curva_tem_meios_tons_e_os_quatro_cantos_sao_iguais(self):
        m = mascara(120, 40, 20)
        self.assertGreater(len(set(m.crop((0, 0, 20, 20)).tobytes())), 12)
        self.assertEqual(m.getpixel((0, 0)), 0)
        self.assertEqual(m.getpixel((60, 0)), 255)
        for giro in (0, 1):
            self.assertEqual(m.tobytes(), m.transpose(giro).tobytes())

    def test_contorno_sem_preenchimento_deixa_o_meio_transparente(self):
        anel = bitmap(32, 32, 16, '', '#ffffff', 2)
        self.assertEqual(anel.getpixel((16, 16))[3], 0)
        self.assertEqual(anel.getpixel((16, 0)), (255, 255, 255, 255))
        cheio = bitmap(32, 32, 8, '#102030', '#ffffff', 1)
        self.assertEqual(cheio.getpixel((16, 16)), (16, 32, 48, 255))

    def test_tamanhos_minimos_nao_quebram(self):
        for w, h, r in ((1, 1, 5), (2, 7, 9), (3, 1, 0), (5, 5, 2.5), (800, 1, 4), (700, 60, 16)):
            self.assertTrue(forma(self.canvas, 0, 0, w, h, r, '#ffffff', tags='t'))
        self.assertTrue(forma(self.canvas, 0, 0, 1, 1, 5, '#ffffff', '#000000', 2))

    def test_repintar_muda_o_tamanho_no_mesmo_item(self):
        item = forma(self.canvas, 10, 10, 110, 50, 20, '#ffffff')
        repintar(self.canvas, item, 5, 5, 115, 55, 25, '#ff0000')
        self.assertEqual(self.canvas.bbox(item), (5, 5, 115, 55))

    def test_imagens_iguais_sao_compartilhadas_e_as_antigas_somem(self):
        for n in range(400):
            self.canvas.delete('all')
            disco(self.canvas, 50, 50, 20, f'#{n:06x}')
            cantos(self.canvas, 0, 0, 300, 100, 22, '#222222')
        self.assertLess(len(self.root._formas_vivas), 220)
        a, b = (disco(self.canvas, x, 50, 20, '#abcdef') for x in (50, 90))
        self.assertEqual(self.canvas.itemcget(a, 'image'), self.canvas.itemcget(b, 'image'))


if __name__ == '__main__':
    unittest.main()
