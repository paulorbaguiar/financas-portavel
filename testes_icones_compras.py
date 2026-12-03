import tempfile
import unittest
from pathlib import Path
from PIL import Image
from app import Aplicativo, tk
from modelo import Banco
from icones_compras import PASTA, catalogo, buscar, validar_icone, foto


class IconesComprasTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.caminho=Path(self.tmp.name)/'teste.sqlite3'
        self.banco=Banco(self.caminho)
        self.campos=dict(descricao='Mesa de trabalho',data_compra='01/01/2026',
            valor_base='90',valor_total='120',quantidade='3',primeiro_vencimento='10/01/2026')
        self.i=self.banco.salvar(self.campos)
        self.root=None

    def tearDown(self):
        if self.root:self.app.fechar()
        else:self.banco.fechar()
        self.tmp.cleanup()

    def test_catalogo_oficial_e_busca_em_portugues(self):
        self.assertGreaterEqual(len(catalogo()),100)
        self.assertIn('MIT',(PASTA/'LICENSE.txt').read_text(encoding='utf-8'))
        self.assertIn('desk',[i['id'] for i in buscar('mesa')])
        self.assertTrue(buscar('oculos'))
        self.assertTrue(all(i['categoria']=='Casa' for i in buscar('', 'Casa')))
        for icone in catalogo():
            with Image.open(PASTA/'png'/f'{icone["id"]}.png') as img:
                self.assertEqual(img.size,(96,96))
                self.assertEqual(img.mode,'RGBA')

    def test_phosphor_cobre_catalogo_e_interface(self):
        from icones_ui import PASTA as UI, desenhar
        self.assertIn('Phosphor',(PASTA/'LICENSE.txt').read_text(encoding='utf-8'))
        self.assertTrue(all(i.get('phosphor') for i in catalogo()))
        for nome in ('wallet','repeat','calendar','plus','eye','eye-closed','back','next','edit','more',
                     'check','close','undo','image','card','list','receipt','info'):
            self.assertTrue((UI/f'{nome}.png').exists(),nome)
            self.assertEqual(desenhar(nome,20,'#ffffff').size,(20,20))
        self.assertEqual(desenhar('nao-existe',18).size,(18,18))

    def test_migracao_preserva_compra_parcelas_e_pagamentos(self):
        p=self.banco.parcelas(self.i)[0]
        self.banco.pagar(p['id'],'02/01/2026','35')
        antes=dict(self.banco.listar()[0]);antes.pop('icone')
        parcelas=[dict(p) for p in self.banco.parcelas(self.i)]
        self.banco.conexao.execute('ALTER TABLE compras DROP COLUMN icone')
        self.banco.conexao.commit();self.banco.fechar()
        self.banco=Banco(self.caminho)
        depois=dict(self.banco.listar()[0])
        self.assertEqual(depois.pop('icone'),'')
        self.assertEqual(depois,antes)
        self.assertEqual([dict(p) for p in self.banco.parcelas(self.i)],parcelas)

    def test_icone_persiste_edicao_antiga_preserva_e_troca_nao_recalcula(self):
        self.banco.salvar({**self.campos,'icone':'desk'},self.i)
        p=self.banco.parcelas(self.i)[0]
        self.banco.pagar(p['id'],'02/01/2026','35')
        parcelas=[dict(p) for p in self.banco.parcelas(self.i)]
        self.banco.salvar(self.campos,self.i)
        self.assertEqual(self.banco.listar()[0]['icone'],'desk')
        self.banco.salvar({**self.campos,'icone':'armchair'},self.i)
        self.assertEqual([dict(p) for p in self.banco.parcelas(self.i)],parcelas)
        self.banco.fechar();self.banco=Banco(self.caminho)
        self.assertEqual(self.banco.listar()[0]['icone'],'armchair')

    def test_identificadores_invalidos_nao_gravam(self):
        antes=dict(self.banco.listar()[0])
        for invalido in ('../app','nao-existe',None):
            with self.assertRaises(ValueError):self.banco.salvar({**self.campos,'icone':invalido},self.i)
        self.assertEqual(dict(self.banco.listar()[0]),antes)
        self.assertEqual(validar_icone(''),'')

    def preparar_ui(self):
        self.root=tk.Tk();self.app=Aplicativo(self.root,self.banco)
        self.root.update()
        self.app.formulario_compra(self.i);self.root.update()

    def test_escolha_restaura_formulario_e_so_grava_ao_confirmar(self):
        self.preparar_ui()
        popup=self.app.popup
        campo=self.app.campos['icone']
        campo.abrir();self.root.update()
        dialogo=campo.dialogo
        dialogo.busca.set('mesa');self.root.update()
        self.assertIn('desk',[i['id'] for i in dialogo.resultados])
        self.assertIs(self.root.grab_current(),dialogo)
        dialogo.escolher('desk');self.root.update()
        self.assertIs(self.root.grab_current(),popup)
        self.assertEqual(self.app.campos['descricao'].get(),self.campos['descricao'])
        self.assertEqual(self.banco.listar()[0]['icone'],'')
        self.app.salvar();self.root.update()
        self.assertEqual(self.banco.listar()[0]['icone'],'desk')
        self.assertIs(foto(self.root,'desk',44),foto(self.root,'desk',44))

    def test_fechar_formulario_descarta_troca_de_icone(self):
        self.preparar_ui()
        self.app.campos['icone'].set('desk')
        self.app.popup.cancelar();self.root.update()
        self.assertEqual(self.banco.listar()[0]['icone'],'')
