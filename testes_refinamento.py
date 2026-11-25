import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path
from types import SimpleNamespace
from app import Aplicativo, tk
from modelo import Banco
from assinaturas import Assinaturas
from acentos import CORES, tons
from neumorfismo import Button, Scrollbar, Progresso, BG
from material_ui import Letreiro


def widgets(parent):
    for w in parent.winfo_children():
        yield w
        yield from widgets(w)


class RefinamentoTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/'teste.db'
        self.b=Banco(self.path)
        self.base=dict(descricao='Produto',data_compra='01/01/2026',valor_base='100',valor_total='100',quantidade='3',primeiro_vencimento='10/01/2026')
        self.root=tk.Tk();self.app=Aplicativo(self.root,self.b)
    def tearDown(self):
        self.root.update_idletasks();self.app.fechar();self.tmp.cleanup()

    def test_cores_persistem_e_campos_opcionais_preservam(self):
        self.assertEqual(len(CORES),16)
        i=self.b.salvar({**self.base,'accent':'Coral'})
        self.b.salvar({**self.base,'descricao':'Renomeado'},i)
        self.assertEqual(self.b.listar()[0]['accent'],'Coral')
        s=self.app.assinaturas_banco
        dados=dict(nome='Serviço',valor='20',tipo='Mensal',dia='10',inicio='01/2026',accent='Azul')
        j=s.salvar(dados)
        self.b.conexao.commit()
        outra=Banco(self.path)
        try:
            self.assertEqual(outra.listar()[0]['accent'],'Coral')
            self.assertEqual(Assinaturas(outra.conexao).obter(j)['accent'],'Azul')
        finally:outra.fechar()
        with self.assertRaises(ValueError):self.b.salvar({**self.base,'accent':'Inexistente'})
        self.b.salvar({**self.base,'accent':'Branco'},i)
        self.assertEqual(self.b.listar()[0]['accent'],'Branco')

    def test_rodapes_alinhados_e_cores(self):
        self.b.salvar({**self.base,'accent':'Menta'})
        self.b.salvar({**self.base,'descricao':'Um produto com nome longo que ocupa mais de uma linha no card','accent':'Azul'})
        self.app.home();self.root.update()
        botoes=[next(w for w in widgets(c) if isinstance(w,Button)) for c in self.app.galeria.cards.values()]
        self.assertEqual(botoes[0].winfo_rooty(),botoes[1].winfo_rooty())
        valores=[c.conteudo.winfo_rooty()+c.conteudo.coords('valor')[1] for c in self.app.galeria.cards.values()]
        self.assertEqual(valores[0],valores[1])
        for card in self.app.galeria.cards.values():
            botao=next(w for w in widgets(card) if isinstance(w,Button))
            grupo=botao.master
            self.assertLessEqual(abs((grupo.winfo_rootx()+grupo.winfo_width()/2)-(card.winfo_rootx()+card.winfo_width()/2)),2)
            x1,_,x2,_=card.conteudo.bbox('ilustracao')
            self.assertGreater(x2-x1,100)
        self.app.nova_compra()
        self.assertNotIn('imagem',self.app.campos)
        self.app.campos['accent'].set('Lilás')
        self.assertEqual(self.app.campos['accent'].get(),'Lilás')

    def test_letreiro_move_so_quando_precisa_e_cancela_ao_sair(self):
        titulo=Letreiro(self.root,'Monitor Samsung Odyssey G5 e caixa de som Redragon')
        titulo.place(x=0,y=0,width=220)
        self.root.update()
        altura=titulo.winfo_height()
        self.assertGreater(titulo.excesso,0)
        x=titulo.coords(titulo.item)[0]
        titulo.cancelar()
        with patch('material_ui.time.monotonic',return_value=titulo.pausa_ate+0.1):
            titulo.avancar()
        self.assertLess(titulo.coords(titulo.item)[0],x)
        titulo.place_configure(width=titulo.text_width+20)
        self.root.update()
        self.assertEqual(titulo.winfo_height(),altura)
        self.assertEqual(titulo.excesso,0)
        self.assertIsNone(titulo.job)
        titulo.place_configure(width=220)
        self.root.update()
        job=titulo.job
        self.assertIsNotNone(job)
        titulo.destroy()
        self.assertNotIn(job,self.root.tk.call('after','info'))

    def test_pagar_proxima_confirma_e_preserva_demais_parcelas(self):
        i=self.b.salvar(self.base)
        with patch('app.messagebox.askyesno',return_value=False):
            self.app.pagar_proxima(i)
        self.assertFalse(any(p['data_pagamento'] for p in self.b.parcelas(i)))
        with patch('app.messagebox.askyesno',return_value=True):
            self.app.pagar_proxima(i)
            self.app.pagar_proxima(i)
        parcelas=self.b.parcelas(i)
        self.assertTrue(parcelas[0]['data_pagamento'])
        self.assertTrue(parcelas[1]['data_pagamento'])
        self.assertIsNone(parcelas[2]['data_pagamento'])
        self.assertEqual(parcelas[0]['valor_pago'],parcelas[0]['valor'])
        self.assertEqual(len(list((self.path.parent/'backups').glob('*.sqlite3'))),2)

    def test_scroll_arraste_teclado_e_ocultacao(self):
        chamadas=[]
        barra=Scrollbar(self.root,lambda *args:chamadas.append(args))
        barra.place(x=0,y=0,width=14,height=250);self.root.update()
        barra.set(0,1);self.assertFalse(barra.find_all())
        barra.set(0,.25);self.assertTrue(barra.find_all())
        inicio,tamanho,_,_=barra.geometry_thumb()
        barra.press(SimpleNamespace(x=7,y=inicio+tamanho/2))
        barra.move(SimpleNamespace(x=7,y=inicio+tamanho/2+30))
        self.assertEqual(chamadas[-1][0],'moveto')
        self.assertGreater(chamadas[-1][1],0)
        barra.release();barra.step(1,'pages')
        self.assertEqual(chamadas[-1],('scroll',1,'pages'))
        barra.goto(1);self.assertEqual(chamadas[-1],('moveto',1))

    def test_contraste_dos_acentos(self):
        def lum(hex):
            v=[int(hex[i:i+2],16)/255 for i in (1,3,5)]
            return sum((x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4)*k for x,k in zip(v,(.2126,.7152,.0722)))
        from material_ui import ACCENTS, TEXT, MUTED, NAV, NAV_TEXT
        for fundo in ACCENTS:
            self.assertGreaterEqual((lum(fundo)+.05)/(lum(TEXT)+.05),4.5)
            self.assertGreaterEqual((lum(fundo)+.05)/(lum(MUTED)+.05),3)
        self.assertGreaterEqual((lum(NAV_TEXT)+.05)/(lum(NAV)+.05),4.5)

if __name__=='__main__':unittest.main()
