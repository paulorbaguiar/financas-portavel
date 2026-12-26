"""O ícone da carta não treme quando a lista rola."""
import time
import unittest
from unittest import mock
from app import Aplicativo, tk
from modelo import Banco


class IconeNaRolagemTests(unittest.TestCase):
    def setUp(self):
        self.banco = Banco(':memory:')
        for i in range(16):
            self.banco.salvar(dict(descricao=f'Compra {i}', valor_base='90', valor_total='90', quantidade='3',
                                   data_compra='01/01/2026', primeiro_vencimento='10/01/2027', icone='shirt'))
        self.root = tk.Tk()
        self.root.geometry('940x640')
        self.app = Aplicativo(self.root, self.banco)
        self.app.home()
        self.rodar(1.5)
        self.linha = list(self.app.lista.itens.values())[2]
        self.tela = self.linha.tela_cartao
        self.repouso = self.x()

    def tearDown(self):
        self.root.update_idletasks()
        self.app.fechar()

    def rodar(self, segundos):
        fim = time.monotonic() + segundos
        while time.monotonic() < fim:
            self.root.update()
            time.sleep(.004)

    def x(self):
        return self.tela.coords('arte')[0]

    def sob_o_ponteiro(self, widget):
        return mock.patch.object(self.linha, 'winfo_containing', return_value=widget)

    def test_configure_sem_mudar_de_tamanho_nao_mexe_no_icone(self):
        # É o que o Tk do Mac manda para cada carta a cada passo de rolagem.
        self.linha.event_generate('<Enter>')
        self.rodar(.4)
        itens = self.tela.find_all()
        antes = self.x()
        self.assertGreater(antes - self.repouso, 5)
        self.tela.event_generate('<Configure>', width=self.tela.winfo_width(), height=self.tela.winfo_height())
        self.assertEqual(self.x(), antes)
        self.assertEqual(self.tela.find_all(), itens)

    def test_mudar_a_largura_redesenha_com_o_icone_onde_estava(self):
        self.linha.event_generate('<Enter>')
        self.rodar(.4)
        itens = self.tela.find_all()
        self.root.geometry('1100x640')
        with self.sob_o_ponteiro(self.linha):
            self.rodar(.3)
        self.assertNotEqual(self.tela.find_all(), itens)
        self.assertGreater(self.x() - self.repouso, 5)

    def test_carta_que_passa_sob_o_ponteiro_ao_rolar_fica_parada(self):
        rolagem = self.app.tela_visivel.rolagem
        rolagem.comando('scroll', 1, 'units')
        with self.sob_o_ponteiro(None):
            self.linha.event_generate('<Enter>')
            self.assertFalse(self.linha.realcada)
            self.linha.event_generate('<Leave>')
            self.rodar(.3)
        self.assertFalse(self.linha.realcada)
        self.assertEqual(self.x(), self.repouso)

    def test_carta_sob_o_ponteiro_responde_quando_a_rolagem_assenta(self):
        self.app.tela_visivel.rolagem.comando('scroll', 1, 'units')
        with self.sob_o_ponteiro(self.linha):
            self.linha.event_generate('<Enter>')
            self.assertFalse(self.linha.realcada)
            self.rodar(.5)
        self.assertTrue(self.linha.realcada)
        self.assertGreater(self.x() - self.repouso, 5)


if __name__ == '__main__':
    unittest.main()
