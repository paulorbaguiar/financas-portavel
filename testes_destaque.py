import unittest
import tkinter as tk
from acentos import CORES, contraste, viva
from editorial_ui import Abre, destaque
from material_ui import Frame, tintas


class DestaqueTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.root.movimento_reduzido = True
        self.root.geometry('1100x400')

    def tearDown(self):
        self.root.destroy()

    def abre(self, nome='Fone', cor='#515b39', **opcoes):
        pagina = Frame(self.root, surface=cor)
        pagina.pack(fill='both', expand=True)
        box = Abre(pagina, nome, 'Saldo restante', 'R$ 110,00', 'Perto de terminar', **opcoes)
        self.root.update()
        return box

    def test_resumo_tem_as_ondas_do_canto(self):
        box = destaque(self.root, 'Saldo', 'R$ 110,00', 'Perto de terminar')
        self.root.update()
        self.assertIn('arc', [box.type(item) for item in box.find_all()])

    def test_abertura_na_cor_da_pagina_com_icone_grande_ao_lado_do_nome_e_do_valor(self):
        box = self.abre(icone='headphones', parcelas=(4, 10))
        self.assertEqual(box.cget('bg'), '#515b39')
        icone, nome, valor = (box.bbox(tag) for tag in ('icone', 'nome', 'valor'))
        self.assertGreater(icone[2] - icone[0], 180)
        self.assertLess(icone[2], nome[0] + 20)
        for texto in (nome, valor):
            self.assertTrue(icone[1] < (texto[1] + texto[3]) / 2 < icone[3])
        self.assertTrue(box.find_withtag('parcelinhas'))

    def test_icone_vazio_ou_desconhecido_usa_o_pacote(self):
        for icone in ('', 'nao-existe'):
            self.assertEqual(self.abre(icone=icone).icone, 'package')

    def test_nome_longo_ganha_segunda_linha_sem_cobrir_o_valor(self):
        self.root.geometry('680x500')
        curto = int(self.abre('Fone').cget('height'))
        box = self.abre('Passagem de ida e volta para Berlim com conexão em Lisboa')
        self.assertGreater(int(box.cget('height')), curto)
        self.assertLessEqual(box.bbox('nome')[3], box.bbox('valor')[1])
        self.assertLessEqual(box.bbox('nome')[2], box.winfo_width())

    def test_icone_fica_parado_e_sem_sombra(self):
        self.root.movimento_reduzido = False
        box = self.abre(icone='headphones')
        posicao = box.coords('icone')
        box.event_generate('<Enter>')
        for _ in range(20):
            self.root.update(); self.root.after(20)
            self.assertEqual(box.coords('icone'), posicao)
        self.assertFalse(box.find_withtag('sombra'))

    def test_assinatura_sem_imagem_leva_a_inicial(self):
        box = self.abre('Spotify', letra='S')
        self.assertEqual(box.itemcget('icone', 'text'), 'S')

    def test_textos_e_botoes_legiveis_sobre_todas_as_cores(self):
        for nome in CORES:
            # A página, a carta e o painel da próxima parcela.
            for cor in (viva(nome), tintas(viva(nome)).botao):
                t = tintas(cor)
                for frente, atras in ((t.texto, cor), (t.suave, cor), (t.texto, t.botao), (t.texto, t.realce),
                                      (t.sobre_forte, t.forte), (t.sobre_forte, t.forte_realce)):
                    self.assertGreaterEqual(contraste(frente, atras), 4.5, (nome, cor, frente, atras))


class IconesGrandesTests(unittest.TestCase):
    def test_todo_icone_do_catalogo_tem_versao_grande(self):
        from icones_compras import catalogo, PASTA
        for icone in catalogo():
            self.assertTrue((PASTA/'png-grande'/f"{icone['id']}.png").exists(), icone['id'])


if __name__ == '__main__':
    unittest.main()
