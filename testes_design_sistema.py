import unittest
from app import Aplicativo, tk
from material_ui import Button, IconButton


def descendentes(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendentes(child)


class DesignSistemaTests(unittest.TestCase):
    def setUp(self):
        from modelo import Banco
        self.banco=Banco(':memory:')
        self.root=tk.Tk()
        self.app=Aplicativo(self.root,self.banco)
        self.root.geometry('940x680')
        self.compra=self.banco.salvar(dict(descricao='Compra de teste',data_compra='01/01/2026',
            valor_base='90',valor_total='120',quantidade='3',primeiro_vencimento='10/01/2026'))
        self.assinatura=self.app.assinaturas_banco.salvar(dict(nome='Serviço de teste',valor='20',
            tipo='Mensal',dia='31',inicio='01/2026',prioridade='Alta',descricao='Descrição preservada.'))

    def tearDown(self):
        self.app.fechar()

    def test_menu_fixo_indica_secao_e_preserva_dados_ao_navegar(self):
        from material_ui import BG, tintas
        from movimento import esperar_movimento
        self.root.movimento_reduzido=True
        antes=list(self.banco.conexao.iterdump())
        for abrir,secao in [(self.app.home,'home'),
                (lambda:self.app.compra(self.compra),'home'),
                (self.app.abrir_assinaturas,'assinaturas'),
                (lambda:self.app.tela_assinaturas.detalhes(self.assinatura),'assinaturas'),
                (self.app.inicio,'inicio'),(self.app.home,'home')]:
            abrir();esperar_movimento(self.root)
            # Num detalhe, o menu fica na mesma cor da página.
            cor=self.app.pagina.cor
            self.assertEqual(cor==BG,not isinstance(self.app.chave_tela,tuple))
            self.assertEqual(self.app.sidebar.surface_color,cor)
            self.assertEqual(self.app.nav_buttons[secao].custom_fill,self.app.cor_selecao(cor))
            self.assertEqual({b.ink for b in self.app.nav_buttons.values()},{tintas(cor).texto})
            topo=self.app.sidebar.winfo_rooty()
            self.app.canvas.yview_moveto(0.8);self.root.update()
            self.assertEqual(self.app.sidebar.winfo_rooty(),topo)
            self.assertTrue(self.app.nav_buttons[secao].winfo_viewable())
        self.assertEqual(list(self.banco.conexao.iterdump()),antes)

    def test_informacoes_acessiveis_em_todas_as_consultas_sem_escrever_dados(self):
        antes=list(self.banco.conexao.iterdump())
        parcela=self.banco.parcelas(self.compra)[0]['id']
        for abrir,titulo in [
            (self.app.home,'Sobre suas compras'),
            (lambda:self.app.compra(self.compra),'Sobre a compra'),
            (lambda:self.app.parcela(parcela),'Sobre a parcela'),
            (self.app.abrir_assinaturas,'Sobre suas assinaturas'),
            (lambda:self.app.tela_assinaturas.detalhes(self.assinatura),'Sobre o serviço')]:
            abrir();self.root.update()
            rota=self.app.chave_tela
            botao=next(w for w in descendentes(self.app.page) if isinstance(w,IconButton) and w.text=='Informações')
            botao.invoke();self.root.update()
            self.assertEqual(self.app.popup.title(),titulo)
            self.app.fechar_popup();self.root.update()
            self.assertEqual(self.app.chave_tela,rota)
        self.assertEqual(list(self.banco.conexao.iterdump()),antes)

    def test_ajuda_do_formulario_preserva_rascunho_e_modalidade(self):
        self.app.nova_compra();self.root.update()
        self.app.campos['descricao'].insert(0,'Rascunho que precisa continuar')
        popup=self.app.popup
        ajuda=next(w for w in descendentes(popup.cabecalho) if isinstance(w,IconButton))
        def fechar_ajuda():
            botoes=[w for w in descendentes(popup) if isinstance(w,Button) and w.text=='Entendi']
            if botoes: botoes[0].invoke()
            else: self.root.after(30,fechar_ajuda)
        self.root.after(30,fechar_ajuda)
        ajuda.invoke();self.root.update()
        self.assertIs(self.app.popup,popup)
        self.assertEqual(self.app.campos['descricao'].get(),'Rascunho que precisa continuar')
        self.assertIs(self.root.grab_current(),popup)

    def test_cobrancas_compactas_mantem_gerenciamento_visivel(self):
        self.root.geometry('1200x860')
        self.app.abrir_assinaturas()
        self.app.tela_assinaturas.detalhes(self.assinatura)
        self.root.update()
        botao=next(w for w in descendentes(self.app.page) if isinstance(w,Button) and w.text=='Cancelar assinatura')
        self.assertLessEqual(botao.winfo_rooty()+botao.winfo_height(),self.root.winfo_rooty()+self.root.winfo_height())
