"""Geometria fixa, contraste e persistência das cores das cartas."""
import unittest
from app import Aplicativo, tk
from modelo import Banco
from acentos import PASTEIS, CORES, tons, tinta
from cartas_ui import CartaCompra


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
            for card in self.app.galeria.cards.values():
                self.assertEqual((card.winfo_width(),card.winfo_height()),(CartaCompra.LARGURA,CartaCompra.ALTURA))
                self.assertEqual(card.fonte.actual('family'),'Impact')
                self.assertEqual(card.fonte.actual('size'),22)
                self.assertEqual(card.titulo.winfo_width(),288)
                self.assertGreaterEqual(card.padding,24)
                self.assertLessEqual(card.acoes.winfo_rootx()+card.acoes.winfo_width(),card.winfo_rootx()+card.winfo_width())
                self.assertGreaterEqual(card.winfo_rooty()+card.winfo_height()-(card.acoes.winfo_rooty()+card.acoes.winfo_height()),30)
            longo=max(self.app.galeria.cards.values(),key=lambda c:len(c.titulo.text))
            self.assertGreater(longo.titulo.excesso,0)
            self.assertIsNotNone(longo.titulo.job)

    def test_proxima_parcela_usa_valor_real_depois_de_pagamento(self):
        parcelas=self.banco.parcelas(self.id)
        self.app.home();self.root.update()
        self.assertEqual(self.app.galeria.cards[self.id].valor_parcela,parcelas[0]['valor'])
        self.banco.pagar(parcelas[0]['id'],'10/02/2026','33,34')
        self.app.home();self.root.update()
        self.assertEqual(self.app.galeria.cards[self.id].valor_parcela,parcelas[1]['valor'])
        card=self.app.galeria.cards[self.id]
        self.assertIn('33,33',card.conteudo.itemcget('parcela','text'))
        self.assertAlmostEqual(card.fracao,1/3)
        self.assertIn('66,66',card.conteudo.itemcget('saldo','text'))
        self.assertEqual(card.conteudo.itemcget('estado','text'),'1 de 3 parcelas quitadas')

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
        self.assertEqual(self.app.galeria.cards[self.id].base,CORES['Lilás'])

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
