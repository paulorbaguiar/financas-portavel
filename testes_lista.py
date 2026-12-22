"""Geometria fixa, contraste e persistência das cores das cartas."""
import unittest
from app import Aplicativo, tk
from modelo import Banco
from acentos import PASTEIS, CORES, tons, tinta, viva


class CartasTests(unittest.TestCase):
    def setUp(self):
        self.banco=Banco(':memory:')
        self.root=tk.Tk()
        self.app=Aplicativo(self.root,self.banco)
        self.id=self.banco.salvar(dict(descricao='Camisa Zara',valor_base='100',valor_total='100',
            quantidade='3',data_compra='01/01/2026',primeiro_vencimento='10/02/2026',accent='Rosa',icone='shirt'))

    def tearDown(self):
        self.root.update_idletasks()
        self.app.fechar()

    def test_medidas_fixas_em_todas_as_larguras_e_titulo_longo(self):
        self.banco.salvar(dict(descricao='Uma compra com um nome muito longo que deve continuar inteiramente visível dentro da área reservada para o título da carta sem alterar o tamanho',
            valor_base='100',valor_total='100',quantidade='3',data_compra='01/01/2026',primeiro_vencimento='10/02/2026',accent='Azul'))
        self.app.home()
        for largura in (940,1200,1500):
            self.root.geometry(f'{largura}x860');self.root.update()
            for linha in self.app.lista.itens.values():
                self.assertGreater(linha.winfo_width(),largura-100)
                self.assertLessEqual(linha.abrir.winfo_rootx()+linha.abrir.winfo_width(),linha.winfo_rootx()+linha.winfo_width())

    def test_saldo_e_vencimento_depois_de_pagamento(self):
        parcelas=self.banco.parcelas(self.id)
        self.banco.pagar(parcelas[0]['id'],'10/02/2026','33,34')
        self.app.home();self.root.update()
        linha=self.app.lista.itens[self.id]
        self.assertIn('R$ 66,66',linha.grid_slaves(row=0,column=5)[0].cget('text'))
        self.assertEqual('R$ 33,33',linha.grid_slaves(row=0,column=3)[0].cget('text'))
        self.assertEqual('R$ 100,00',linha.grid_slaves(row=0,column=4)[0].cget('text'))
        self.assertEqual('10/03/2026',linha.grid_slaves(row=0,column=1)[0].cget('text'))

    def test_cor_editada_so_grava_ao_salvar_e_aparece_no_card(self):
        antes=list(self.banco.conexao.iterdump())
        self.app.formulario_compra(self.id);self.root.update()
        self.app.campos['accent'].set('Menta')
        self.app.popup.cancelar();self.root.update()
        self.assertEqual(list(self.banco.conexao.iterdump()),antes)
        self.app.formulario_compra(self.id);self.root.update()
        self.app.campos['accent'].set('Lilás')
        self.app.salvar();self.app.home();self.root.update()
        self.assertEqual(self.banco.listar()[0]['accent'],'Lilás')
        linha=self.app.lista.itens[self.id]
        # A linha inteira na cor da compra, com o ícone grande saindo pela borda.
        self.assertEqual(linha.cor_cartao,viva('Lilás'))
        self.assertEqual(linha.tela_cartao.itemcget('cartao','fill'),viva('Lilás'))
        x0,y0,x1,y1=linha.tela_cartao.bbox('arte')
        self.assertLess(x0,0);self.assertGreater(y1,linha.tela_cartao.winfo_height())
        self.assertLessEqual(x1,linha.grid_slaves(row=0,column=1)[0].winfo_x()+14)

    def test_linhas_sao_cartas_separadas_com_cantos_arredondados(self):
        self.app.home();self.root.update()
        linha=self.app.lista.itens[self.id]
        self.assertTrue(linha.tela_cartao.find_withtag('cartao'))
        self.assertIn('8',str(linha.pack_info()['pady']))
        # A carta cobre a linha inteira, inclusive o respiro interno.
        self.assertEqual(linha.tela_cartao.winfo_width(),linha.winfo_width())
        # O realce clareia a carta e volta ao tom original.
        base=linha.cor_cartao
        linha.pintar('#3a3a3a');self.assertEqual(linha.grid_slaves(row=0,column=2)[0].cget('bg'),'#3a3a3a')
        linha.pintar(base);self.assertEqual(linha.tela_cartao.itemcget('cartao','fill'),base)

    def test_quinze_pasteis_e_contraste_de_texto_e_botoes(self):
        def lum(cor):
            rgb=[int(cor[i:i+2],16)/255 for i in (1,3,5)]
            return sum((v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4)*p for v,p in zip(rgb,(.2126,.7152,.0722)))
        self.assertEqual(len(PASTEIS),15)
        for nome in CORES:
            base,detalhe=tons(nome)
            self.assertNotEqual(base,detalhe)
            for cor in (base,detalhe):
                a,b=sorted((lum(cor),lum(tinta(cor))))
                self.assertGreaterEqual((b+.05)/(a+.05),4.5)
