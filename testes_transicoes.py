"""Navegação interrompida e atualização sem perda de contexto, com banco fictício."""
import tempfile
import time
import unittest
from pathlib import Path
from app import Aplicativo, tk
from modelo import Banco
from material_ui import Button, Combobox, foto_superficie, BG, INSET


class TransicoesTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.banco=Banco(Path(self.tmp.name)/'teste.db')
        for i in range(12):
            self.banco.salvar(dict(descricao=f'Compra {i}',data_compra='01/01/2026',
                valor_base='90',valor_total='90',quantidade='3',primeiro_vencimento='10/01/2026'))
        self.root=tk.Tk()
        self.erros=[]
        self.root.report_callback_exception=lambda *erro:self.erros.append(erro)
        self.app=Aplicativo(self.root,self.banco)
        self.root.update()

    def tearDown(self):
        self.app.fechar()
        self.tmp.cleanup()

    def estabilizar(self):
        limite=time.monotonic()+3
        self.root.update()
        while self.app.transicao_job and time.monotonic()<limite:
            self.root.update()
            time.sleep(0.005)

    def test_trocas_rapidas_exibem_apenas_destino_final(self):
        for _ in range(5):
            self.app.home()
            self.app.inicio()
            self.app.abrir_assinaturas()
        self.app.home()
        self.estabilizar()
        self.assertEqual(self.app.rota,'home')
        self.assertEqual(len(self.app.canvas.find_all()),1)
        self.assertEqual(self.app.canvas.coords(self.app.page_id),[0.,0.])
        self.assertIsNone(self.app.transicao_job)
        self.assertFalse(self.erros)

    def test_cortina_cobre_montagem_e_retorno_em_cache_usa_so_um_traco(self):
        self.app.home()
        cortina=self.app.cortina
        self.assertTrue(cortina.winfo_ismapped())
        self.assertEqual(cortina.winfo_height(),self.app.area_paginas.winfo_height())
        self.assertEqual(cortina.legenda.cget('text'),'Compras')
        self.estabilizar()
        self.app.inicio()
        self.assertEqual(cortina.winfo_height(),3)
        self.estabilizar()
        limite=time.monotonic()+1
        while cortina.winfo_ismapped() and time.monotonic()<limite:
            self.root.update()
            time.sleep(.005)
        self.assertFalse(cortina.winfo_ismapped())
        self.assertIsNone(cortina.job)
        self.assertFalse(self.erros)

    def test_atualizacao_e_retorno_preservam_rolagem(self):
        self.app.home();self.estabilizar()
        self.app.canvas.yview_moveto(0.35)
        antes=self.app.canvas.yview()[0]
        self.app.home();self.estabilizar()
        self.assertAlmostEqual(self.app.canvas.yview()[0],antes,places=2)
        self.app.compra(self.banco.listar()[0]['id']);self.estabilizar()
        self.app.home();self.estabilizar()
        self.assertAlmostEqual(self.app.canvas.yview()[0],antes,places=2)
        widgets=self.app.mes_widgets
        self.app.trocar_mes(1)
        self.assertEqual(self.app.mes_widgets,widgets)
        self.assertFalse(self.erros)

    def test_roda_de_precisao_e_cancelamento_ao_navegar(self):
        self.app.home()
        self.estabilizar()
        canvas=self.app.canvas
        canvas.yview_moveto(0.25)
        antes=canvas.canvasy(0)
        canvas.event_generate('<MouseWheel>',delta=-30)
        self.assertEqual(canvas.canvasy(0)-antes,16)
        canvas.event_generate('<MouseWheel>',delta=-120)
        posicao=canvas.canvasy(0)
        self.app.inicio()
        self.estabilizar()
        self.app.home()
        self.estabilizar()
        self.assertEqual(canvas.canvasy(0),posicao)
        self.assertIsNone(self.app.pagina.rolagem.job)

    def test_fechar_popup_antes_da_exibicao(self):
        self.app.nova_compra()
        self.app.fechar_popup()
        self.estabilizar()
        self.assertIsNone(self.root.grab_current())
        self.assertFalse(self.erros)

    def test_tela_anterior_fica_imovel_ate_o_destino_estar_pronto(self):
        self.app.home()
        self.estabilizar()
        compras=self.app.canvas
        compras.yview_moveto(0.4)
        self.root.update()
        antes=compras.canvasy(0)
        self.assertGreater(antes,0)
        self.app.inicio()
        self.assertTrue(compras.winfo_viewable())
        self.assertEqual(compras.canvasy(0),antes)
        self.estabilizar()
        self.app.home()
        self.estabilizar()
        self.assertIs(self.app.canvas,compras)
        self.assertEqual(compras.canvasy(0),antes)

    def test_retorno_reutiliza_widgets_e_fundos_prontos(self):
        self.app.home();self.estabilizar()
        page=self.app.page
        cards=tuple(self.app.galeria.cards.values())
        self.app.inicio();self.estabilizar()
        self.app.home();self.estabilizar()
        self.assertIs(self.app.page,page)
        self.assertEqual(tuple(self.app.galeria.cards.values()),cards)
        for card in cards:
            self.assertEqual(card.last_size,(card.winfo_width(),card.winfo_height()))
            self.assertIsNone(card.render_job)
        self.assertEqual(len(self.app.canvas.find_all()),1)

    def test_pagamento_invalida_resumo_em_cache(self):
        self.app.home();self.estabilizar()
        page=self.app.page
        saldo=self.app.geral['saldo']
        p=self.banco.parcelas(self.banco.listar()[0]['id'])[0]
        self.banco.pagar(p['id'],'02/01/2026','30')
        self.app.home();self.estabilizar()
        self.assertIsNot(self.app.page,page)
        self.assertEqual(self.app.geral['saldo'],saldo-3000)

    def test_publicacao_nao_expoe_reorganizacao_posterior(self):
        self.app.inicio();self.estabilizar()
        self.app.home()
        pagina=self.app.page
        mudancas=[]
        def observar(event):
            if not self.app.preparando and str(event.widget).startswith(str(pagina)+'.'):
                mudancas.append(str(event.widget))
        self.root.bind_all('<Configure>',observar,add='+')
        self.estabilizar()
        limite=time.monotonic()+0.1
        while time.monotonic()<limite:
            self.root.update();time.sleep(0.005)
        self.assertFalse(mudancas)
        self.root.unbind_all('<Configure>')

    def test_alteracao_por_outra_conexao_invalida_cache(self):
        self.app.home();self.estabilizar()
        page=self.app.page
        outra=Banco(Path(self.tmp.name)/'teste.db')
        try:
            p=outra.parcelas(outra.listar()[0]['id'])[0]
            outra.pagar(p['id'],'02/01/2026','30')
        finally: outra.fechar()
        self.app.home();self.estabilizar()
        self.assertIsNot(self.app.page,page)
        self.assertEqual(self.app.geral['pago'],3000)

    def test_cache_limitado_e_redimensionamento_no_retorno(self):
        self.app.home();self.estabilizar()
        self.app.inicio();self.estabilizar()
        self.root.geometry('1500x860');self.root.update()
        self.app.home();self.estabilizar()
        self.assertEqual(self.app.galeria.colunas,3)
        for compra in self.banco.listar()[:8]:
            self.app.compra(compra['id']);self.estabilizar()
        self.assertLessEqual(len(self.app.cache_telas),5)
        self.assertEqual(len(self.app.canvas.find_all()),1)
        self.assertFalse(self.erros)

    def test_dropdown_nativo_animado_e_escape(self):
        self.app.nova_compra();self.root.update()
        combo=self.app.campos['data_compra'].mes
        self.assertIsInstance(combo,Combobox)
        combo.focus_force()
        self.root.tk.call('ttk::combobox::Post',combo)
        self.root.update()
        limite=time.monotonic()+1
        while time.monotonic()<limite and combo.movimento.job:
            self.root.update();time.sleep(0.005)
        self.root.update()
        pop=combo.popdown
        self.assertTrue(int(self.root.tk.call('winfo','ismapped',pop)))
        self.assertAlmostEqual(float(self.root.tk.call('wm','attributes',pop,'-alpha')),1,places=2)
        lista=str(pop)+'.f.l'
        self.root.tk.call('event','generate',lista,'<Escape>')
        self.root.update()
        self.assertFalse(int(self.root.tk.call('winfo','ismapped',pop)))
        combo.set('07')
        self.assertEqual(combo.get(),'07')
        self.app.fechar_popup();self.root.update()
        self.assertFalse(self.erros)

    def test_hover_interrompido_e_janela_fade(self):
        self.app.nova_compra();self.root.update()
        popup=self.app.popup
        botao=Button(popup.body,'Teste',lambda:None);botao.pack()
        self.root.update()
        for _ in range(12):
            botao.realcar(True);botao.realcar(False)
        limite=time.monotonic()+1
        while (botao.movimento.job or popup._aparecer.job) and time.monotonic()<limite:
            self.root.update();time.sleep(0.005)
        self.assertEqual(botao.cor_atual,INSET)
        self.assertAlmostEqual(popup.attributes('-alpha'),1,places=2)
        botao.realcar(True)
        self.app.fechar_popup();self.root.update()
        self.assertFalse(self.erros)

    def test_bitmaps_compartilhados_na_mesma_janela(self):
        primeira=foto_superficie(self.root,400,200,BG)
        segunda=foto_superficie(self.root,400,200,BG)
        self.assertIs(primeira,segunda)
