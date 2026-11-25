import unittest
from app import Aplicativo, tk
from modelo import Banco


class TabelaParcelasTests(unittest.TestCase):
    def setUp(self):
        self.banco=Banco(':memory:')
        self.compra=self.banco.salvar(dict(descricao='Compra de teste',data_compra='01/01/2026',
            valor_base='150',valor_total='150',quantidade='15',primeiro_vencimento='10/01/2026'))
        self.parcelas=self.banco.parcelas(self.compra)
        self.banco.pagar(self.parcelas[0]['id'],'02/01/2026','9')
        self.root=tk.Tk()
        self.app=Aplicativo(self.root,self.banco)
        self.root.geometry('940x680')
        self.app.compra(self.compra)
        self.root.update()

    def tearDown(self):
        self.app.fechar()

    def test_simbolos_abrem_parcela_certa_sem_registrar_pagamento(self):
        grade=self.app.lista_parcelas
        self.assertEqual(grade.botoes[0].icon,'check')
        self.assertIn('9,00',grade.botoes[0].text)
        self.assertEqual(grade.botoes[1].text,'Pagar')
        grade.botoes[1].invoke()
        self.root.update()
        self.assertEqual(self.app.parcela_id,self.parcelas[1]['id'])
        self.assertIsNone(self.banco.parcela(self.parcelas[1]['id'])['data_pagamento'])

    def test_ultima_parcela_visivel_ao_navegar_e_redimensionar(self):
        grade=self.app.lista_parcelas
        itens=grade.corpo.find_all()
        comandos=tuple(grade.corpo._tclCommands)
        self.assertLess(grade.corpo.yview()[1],1)
        grade.mostrar_linha(14)
        self.root.update()
        self.assertGreater(grade.corpo.yview()[0],0)
        botao=grade.botoes[-1]
        self.assertGreaterEqual(botao.winfo_rooty(),grade.corpo.winfo_rooty())
        self.assertLessEqual(botao.winfo_rooty()+botao.winfo_height(),grade.corpo.winfo_rooty()+grade.corpo.winfo_height())
        self.root.geometry('1200x860')
        self.root.update()
        self.assertAlmostEqual(grade.corpo.coords(grade.janelas[-1])[0],grade.centros[4])
        self.assertEqual(grade.corpo.find_all(),itens)
        self.assertEqual(tuple(grade.corpo._tclCommands),comandos)

    def test_cancelada_preserva_quitadas_e_mostra_demais_com_x(self):
        self.banco.cancelar(self.compra,'0')
        self.app.compra(self.compra)
        self.root.update()
        grade=self.app.lista_parcelas
        self.assertEqual(grade.botoes[0].icon,'check')
        self.assertEqual(grade.botoes[1].icon,'close')
        self.assertIn('Cancelada',grade.botoes[1].text)
