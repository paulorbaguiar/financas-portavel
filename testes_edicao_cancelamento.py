import sqlite3
import tempfile
import unittest
from pathlib import Path
from datetime import date
from unittest.mock import patch
from modelo import Banco
from resumo import calcular, mensal
from assinaturas import Assinaturas
from app import Aplicativo, tk
from ui_basica import SeletorData


class EdicaoTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name)/'dados.db'
        self.b = Banco(self.path)
        self.campos = dict(descricao='Compra',data_compra='01/01/2026',valor_base='90',valor_total='120',quantidade='3',primeiro_vencimento='31/01/2026')
        self.i = self.b.salvar(self.campos)

    def tearDown(self):
        self.b.fechar()
        self.temp.cleanup()

    def test_edicao_preserva_pagas_e_recalcula_pendentes(self):
        primeira = self.b.parcelas(self.i)[0]
        self.b.pagar(primeira['id'],'15/01/2026','35')
        paga = dict(self.b.parcela(primeira['id']))
        novos = {**self.campos,'valor_base':'150','valor_total':'180','quantidade':'4'}
        self.b.salvar(novos,self.i)
        parcelas = self.b.parcelas(self.i)
        self.assertEqual(len(parcelas),4)
        self.assertEqual(dict(self.b.parcela(primeira['id'])),paga)
        self.assertEqual(sum(p['valor'] for p in parcelas),18000)
        self.assertEqual(sum(p['juros'] for p in parcelas),3000)
        self.assertEqual([p['vencimento'] for p in parcelas],['2026-01-31','2026-02-28','2026-03-31','2026-04-30'])
        self.assertEqual(calcular(self.b)['saldo'],14000)
        antes = [dict(p) for p in parcelas]
        with self.assertRaises(ValueError):
            self.b.salvar({**novos,'valor_total':'20','valor_base':'10'},self.i)
        self.assertEqual([dict(p) for p in self.b.parcelas(self.i)],antes)
        self.assertEqual(self.b.listar()[0]['valor_total'],18000)

    def test_cancelamento_reembolso_e_persistencia(self):
        p = self.b.parcelas(self.i)[0]
        self.b.pagar(p['id'],'15/01/2026','40')
        antes = [dict(p) for p in self.b.parcelas(self.i)]
        self.b.cancelar(self.i,'15')
        r = calcular(self.b)
        self.assertEqual((r['saldo'],r['pago_canceladas'],r['reembolsos']),(0,4000,1500))
        self.assertEqual(r['compras'][0]['situacao'],'Cancelada')
        self.assertEqual(mensal(self.b,2026,2)['total'],0)
        self.assertEqual([dict(p) for p in self.b.parcelas(self.i)],antes)
        with self.assertRaises(ValueError): self.b.cancelar(self.i,'41')
        with self.assertRaises(ValueError): self.b.pagar(antes[1]['id'],'15/01/2026','40')
        with self.assertRaises(ValueError): self.b.desfazer(p['id'])
        self.b.cancelar(self.i,'40')
        self.b.fechar()
        self.b = Banco(self.path)
        self.assertEqual(self.b.listar()[0]['reembolso'],4000)
        self.assertEqual(self.b.listar()[0]['cancelada'],1)

    def test_sem_pagamentos_regera_e_cancela_sem_reembolso(self):
        self.b.salvar({**self.campos,'quantidade':'2','primeiro_vencimento':'28/02/2026'},self.i)
        self.assertEqual([p['valor'] for p in self.b.parcelas(self.i)],[6000,6000])
        self.b.cancelar(self.i)
        self.assertEqual(calcular(self.b)['saldo'],0)

    def test_interface_datas_prioridade_e_cancelamento(self):
        root = tk.Tk()
        root.withdraw()
        try:
            seletor = SeletorData(root,'31/01/2024')
            seletor.mes.set('02'); seletor.ajustar()
            self.assertEqual(seletor.get(),'29/02/2024')
            seletor.ano.set('2025'); seletor.ajustar()
            self.assertEqual(seletor.get(),'28/02/2025')
            self.assertEqual(str(seletor.mes.cget('state')),'readonly')
            app = Aplicativo(root,self.b)
            app.home()
            app.nova_compra()
            self.assertIsInstance(app.campos['data_compra'],SeletorData)
            app.popup.cancelar()
            app.compra(self.i)
            app.formulario_compra(self.i)
            app.campos['quantidade'].delete(0,'end'); app.campos['quantidade'].insert(0,'4')
            app.salvar()
            self.assertEqual(len(self.b.parcelas(self.i)),4)
            app.formulario_cancelamento()
            with patch('app.messagebox.askyesno',return_value=True): app.cancelar_compra()
            self.assertTrue(self.b.listar()[0]['cancelada'])
            app.abrir_assinaturas(); app.tela_assinaturas.editar()
            prioridade = app.tela_assinaturas.campos['prioridade']
            self.assertEqual(prioridade.cget('values'),('Alta','Média','Baixa'))
            self.assertEqual(str(prioridade.cget('state')),'readonly')
            self.assertIsInstance(app.tela_assinaturas.campos['inicio'],SeletorData)
        finally:
            root.update_idletasks()
            root.destroy()

    def test_prioridade_invalida(self):
        s = Assinaturas(self.b.conexao)
        with self.assertRaises(ValueError):
            s.salvar(dict(nome='Teste',valor='10',dia='1',inicio='01/2026',tipo='Mensal',prioridade='Urgente'))

    def test_migracao_banco_anterior(self):
        antigo = Path(self.temp.name)/'antigo.db'
        with sqlite3.connect(antigo) as conn:
            conn.execute("CREATE TABLE compras (id INTEGER PRIMARY KEY, descricao TEXT, data_compra TEXT, valor_base INTEGER, valor_total INTEGER, quantidade INTEGER, primeiro_vencimento TEXT)")
            conn.execute("INSERT INTO compras VALUES (1,'Antiga','2026-01-01',1000,1000,1,'2026-02-01')")
        conn.close()
        banco = Banco(antigo)
        try:
            self.assertEqual(banco.listar()[0]['cancelada'],0)
            self.assertEqual(banco.listar()[0]['reembolso'],0)
            self.assertEqual(banco.listar()[0]['descricao'],'Antiga')
            self.assertEqual(banco.parcelas(1)[0]['valor'],1000)
        finally:
            banco.fechar()

if __name__ == '__main__': unittest.main()
