import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from app import Aplicativo, tk
from modelo import Banco
from material_ui import BG, SURFACE, TEXT, MUTED, INSET, HOVER, SELECTED, Button


def descendentes(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendentes(child)


class NeumorfismoTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.b=Banco(Path(self.temp.name)/'teste.db')
        self.i=self.b.salvar(dict(descricao='Compra de teste',data_compra='01/01/2026',valor_base='90',valor_total='120',quantidade='3',primeiro_vencimento='10/01/2026'))
        self.root=tk.Tk()
        self.app=Aplicativo(self.root,self.b)

    def tearDown(self):
        self.root.update_idletasks()
        self.app.fechar()
        self.temp.cleanup()

    def test_consultas_sem_formularios(self):
        self.app.home()
        self.root.update()
        self.assertFalse(any(w.winfo_class() in ('TEntry','TCombobox','Treeview') for w in descendentes(self.app.page)))
        self.assertEqual(len(self.app.lista.itens),1)
        self.app.compra(self.i)
        self.assertFalse(any(w.winfo_class() in ('TEntry','TCombobox') for w in descendentes(self.app.page)))
        self.app.formulario_compra(self.i)
        self.root.update()
        self.assertIs(self.app.campos['descricao'].winfo_toplevel(),self.root)
        self.assertIsNone(self.root.grab_current())
        self.app.folha.cancelar()
        self.assertIsNone(self.app.folha)
        self.assertIsNone(self.root.grab_current())
        self.app.abrir_assinaturas()
        self.assertFalse(any(w.winfo_class() in ('TEntry','TCombobox','Treeview') for w in descendentes(self.app.page)))

    def test_validacao_nao_fecha_formulario_nem_salva(self):
        self.app.home();self.app.nova_compra()
        self.app.campos['descricao'].insert(0,'Rascunho incompleto')
        self.app.salvar();self.root.update()
        self.assertTrue(self.app.folha.erro.winfo_manager())
        self.assertIn('valor',self.app.folha.erro.cget('text').lower())
        self.assertTrue(self.app.folha.winfo_exists())
        self.assertEqual(len(self.b.listar()),1)
        self.app.folha.cancelar()
        self.app.nova_compra()
        self.assertEqual(self.app.campos['descricao'].get(),'Rascunho incompleto')

    def test_cards_responsivos_e_botoes(self):
        for indice in range(3):
            self.b.salvar(dict(descricao='Compra '+str(indice),data_compra='01/01/2026',valor_base='10',valor_total='10',quantidade='1',primeiro_vencimento='10/01/2026'))
        self.app.home()
        for largura in (940,1200):
            self.root.geometry(f'{largura}x680');self.root.update()
            for linha in self.app.lista.itens.values():
                self.assertGreaterEqual(linha.winfo_width(),largura-100)
                self.assertTrue(linha.abrir.winfo_viewable())
        comandos=[w for w in descendentes(self.app.page) if isinstance(w,Button) and 'Nova compra' in w.text]
        self.assertEqual(len(comandos),1)
        comandos[0].invoke()
        self.root.update()
        self.assertTrue(self.app.folha.winfo_viewable())

    def test_confirmacao_cancela_com_esc_e_solta_o_teclado(self):
        from avisos import messagebox
        popup=self.root
        self.root.update()
        def fechar_aviso():
            for w in popup.winfo_children():
                if isinstance(w,tk.Toplevel):
                    w.event_generate('<Escape>')
        popup.after(150,fechar_aviso)
        self.assertFalse(messagebox.askyesno('Confirmação','Ação de teste',parent=popup))
        self.assertIsNone(self.root.grab_current())

    def test_sombras_desaparecem_no_fundo(self):
        from neumorfismo import superficie
        fundo=tuple(int(BG[i:i+2],16) for i in (1,3,5))
        for w,h in ((550,300),(200,56)):
            for pressionado in (False,True):
                img=superficie(w,h,pressionado).convert('RGB')
                borda=[img.getpixel((x,y)) for x in range(w) for y in (0,h-1)]
                borda += [img.getpixel((x,y)) for y in range(h) for x in (0,w-1)]
                self.assertLessEqual(max(abs(a-b) for pixel in borda for a,b in zip(pixel,fundo)),1)
            normal=superficie(w,h).convert('RGB')
            # O material agora forma uma camada distinta, em vez de relevo no fundo.
            self.assertNotEqual(normal.getpixel((w//2,h//2)),fundo)
            if h<=80:
                self.assertNotEqual(superficie(w,h).tobytes(),superficie(w,h,True).tobytes())

    def test_controles_arredondados_e_foco_sem_pontilhado(self):
        from tkinter import ttk
        from types import SimpleNamespace
        style=ttk.Style(self.root)
        self.assertEqual(style.layout('TEntry')[0][0],'Material.field')
        self.assertEqual(style.layout('TCombobox')[0][0],'Material.field')
        self.assertNotIn('Treeheading.border',str(style.layout('Treeview.Heading')))
        self.app.home();self.app.nova_compra();self.root.update()
        campo=self.app.campos['data_compra']
        self.assertEqual(str(campo.mes.cget('state')),'readonly')
        self.assertLessEqual(campo.winfo_rootx()+campo.winfo_width(),self.app.folha.winfo_rootx()+self.app.folha.winfo_width())
        botao=next(w for w in descendentes(self.app.folha) if isinstance(w,Button))
        botao.press(SimpleNamespace(x=20,y=20));self.root.update()
        self.assertTrue(botao.mouse_focus)
        for item in botao.find_all():
            if botao.type(item) in ('line','rectangle'):
                self.assertFalse(botao.itemcget(item,'dash'))
        botao.blur();self.assertFalse(botao.mouse_focus)

    def test_contraste_textos(self):
        def luminancia(cor):
            rgb=[int(cor[i:i+2],16)/255 for i in (1,3,5)]
            rgb=[v/12.92 if v<=0.04045 else ((v+0.055)/1.055)**2.4 for v in rgb]
            return sum(v*p for v,p in zip(rgb,(0.2126,0.7152,0.0722)))
        for fg in (TEXT,MUTED):
            for bg in (BG,INSET,SURFACE,HOVER):
                self.assertGreaterEqual((luminancia(fg)+0.05)/(luminancia(bg)+0.05),4.5)
        self.assertGreaterEqual((luminancia(TEXT)+0.05)/(luminancia(SELECTED)+0.05),4.5)

if __name__=='__main__':unittest.main()
