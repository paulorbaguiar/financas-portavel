import tempfile
import unittest
from pathlib import Path
from modelo import Banco, dinheiro, moeda


class CadastroTests(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.TemporaryDirectory()
        self.caminho = Path(self.pasta.name) / 'compras.sqlite3'
        self.banco = Banco(self.caminho)
        self.campos = dict(descricao='Notebook', data_compra='06/09/2026', valor_base='3.000,00', valor_total='3.300,00', quantidade='10', primeiro_vencimento='10/10/2026')

    def tearDown(self):
        self.banco.fechar()
        self.pasta.cleanup()

    def test_persistencia_e_edicao(self):
        identificador = self.banco.salvar(self.campos)
        self.banco.fechar()
        self.banco = Banco(self.caminho)
        r = self.banco.listar()[0]
        self.assertEqual(r['valor_total'] - r['valor_base'], 30000)
        self.assertEqual(r['primeiro_vencimento'], '2026-10-10')
        self.campos['descricao'] = 'Notebook pessoal'
        self.banco.salvar(self.campos, identificador)
        self.assertEqual(len(self.banco.listar()), 1)
        self.assertEqual(self.banco.listar()[0]['descricao'], 'Notebook pessoal')

    def test_sem_juros(self):
        self.campos['valor_total'] = ''
        self.banco.salvar(self.campos)
        self.assertEqual(self.banco.listar()[0]['valor_total'], 300000)

    def test_invalidos_nao_salvam(self):
        for chave, valor in [('descricao', ' '), ('valor_base', '-10'), ('valor_total', '2.000'), ('quantidade', '0'), ('quantidade', '2,5'), ('data_compra', '31/02/2026'), ('primeiro_vencimento', '01/01/2026')]:
            with self.subTest(chave=chave, valor=valor):
                with self.assertRaises(ValueError):
                    self.banco.salvar({**self.campos, chave: valor})
        self.assertEqual(len(self.banco.listar()), 0)

    def test_centavos_e_formatacao(self):
        self.assertEqual(dinheiro('1.234,56'), 123456)
        self.assertEqual(dinheiro('0,01'), 1)
        self.assertEqual(moeda(0), 'R$ 0,00')
        self.assertEqual(moeda(99999), 'R$ 999,99')
        self.assertEqual(moeda(123456789), 'R$ 1.234.567,89')
        with self.assertRaises(ValueError):
            dinheiro('12.34')


if __name__ == '__main__':
    unittest.main()
