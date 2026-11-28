"""Filtro sem alterar totais e antecipação de parcelas escolhidas na tabela."""
import tempfile
import unittest
from datetime import date
from pathlib import Path
from app import Aplicativo, tk
from modelo import Banco, situacao
from material_ui import IconButton


def descendentes(widget):
    for filho in widget.winfo_children():
        yield filho
        yield from descendentes(filho)


class FiltroPagamentosTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/'teste.sqlite3'
        self.banco=Banco(self.path)
        self.root=tk.Tk()
        self.app=Aplicativo(self.root,self.banco)
        self.dados=dict(descricao='Compra colorida',valor_base='120',valor_total='120',quantidade='3',
            data_compra='01/01/2026',primeiro_vencimento=f'10/01/{date.today().year+1}',accent='Rosa')
        self.pendente=self.banco.salvar(self.dados)
        self.quitada=self.banco.salvar({**self.dados,'descricao':'Compra quitada'})
        for p in self.banco.parcelas(self.quitada):self.banco.pagar(p['id'],'01/02/2026','40')

    def tearDown(self):
        self.root.update_idletasks()
        self.app.fechar()
        self.tmp.cleanup()

    def test_oculta_por_padrao_mantem_cor_sem_mudar_dados_ou_totais(self):
        self.app.home();self.root.update()
        self.assertEqual(set(self.app.lista.itens),{self.pendente})
        olho=next(w for w in descendentes(self.app.page) if isinstance(w,IconButton) and w.icon=='eye-closed')
        antes=list(self.banco.conexao.iterdump())
        totais=self.app.geral.copy()
        olho.invoke();self.root.update()
        self.assertEqual(set(self.app.lista.itens),{self.pendente,self.quitada})
        card=self.app.lista.itens[self.quitada]
        self.assertEqual(card.grid_slaves(row=1,column=2)[0].cget('text'),'Concluída')
        from acentos import CORES
        self.assertEqual(self.banco.listar()[0]['accent'],'Rosa')
        self.assertFalse(card.grid_slaves(row=0,column=6))
        self.assertTrue(any(isinstance(w,IconButton) and w.icon=='eye' for w in descendentes(self.app.page)))
        self.assertEqual(self.app.geral,totais)
        self.assertEqual(list(self.banco.conexao.iterdump()),antes)
        self.app.inicio();self.app.home();self.root.update()
        self.assertIn(self.quitada,self.app.lista.itens)
        self.app.alternar_quitadas();self.root.update()
        self.assertNotIn(self.quitada,self.app.lista.itens)

    def test_preferencia_reaberta_e_desfazer_retorna_compra_com_sua_cor(self):
        self.app.alternar_quitadas();self.root.update()
        self.app.fechar()
        self.banco=Banco(self.path)
        self.root=tk.Tk();self.app=Aplicativo(self.root,self.banco)
        self.assertTrue(self.app.mostrar_quitadas)
        self.app.alternar_quitadas()
        self.banco.desfazer(self.banco.parcelas(self.quitada)[0]['id'])
        self.app.home();self.root.update()
        self.assertIn(self.quitada,self.app.lista.itens)
        card=self.app.lista.itens[self.quitada]
        self.assertTrue(card.grid_slaves(row=0,column=6))
        self.assertEqual(self.banco.listar()[0]['accent'],'Rosa')

    def test_pagar_parcela_futura_da_tabela_nao_quita_as_anteriores(self):
        parcelas=self.banco.parcelas(self.pendente)
        self.app.compra(self.pendente);self.root.update()
        self.app.lista_parcelas.botoes[2].invoke();self.root.update()
        self.assertEqual(self.app.parcela_id,parcelas[2]['id'])
        self.assertEqual(self.app.popup.title(),'Registrar pagamento')
        self.assertFalse(any(p['data_pagamento'] for p in self.banco.parcelas(self.pendente)))
        self.app.pagar();self.root.update()
        novas=self.banco.parcelas(self.pendente)
        self.assertFalse(novas[0]['data_pagamento']);self.assertFalse(novas[1]['data_pagamento'])
        self.assertEqual(novas[2]['valor_pago'],4000)
        self.assertEqual(situacao(novas[2]),'Antecipada')

    def test_todas_quitadas_exibe_estado_vazio_e_botao_revela_historico(self):
        for p in self.banco.parcelas(self.pendente):self.banco.pagar(p['id'],'01/02/2026','40')
        self.app.home();self.root.update()
        self.assertFalse(self.app.lista.itens)
        self.assertTrue(any(w.winfo_class()=='TLabel' and w.cget('text')=='Suas compras estão quitadas' for w in descendentes(self.app.page)))
        self.app.alternar_quitadas();self.root.update()
        self.assertEqual(len(self.app.lista.itens),2)
