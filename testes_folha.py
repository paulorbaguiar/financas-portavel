"""Formulários dentro da janela: nenhum deles prende a pessoa."""
import tempfile
import time
import tkinter as tk
import unittest
from datetime import date
from pathlib import Path

from app import Aplicativo
from cartoes_ui import formulario_cartao, gerenciar_cartoes
from folha import Faixa, Folha
from modelo import Banco


class FolhaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.b = Banco(Path(self.tmp.name) / 'compras.sqlite3')
        self.i = self.b.salvar(dict(descricao='Mesa', data_compra='01/01/2026', valor_base='90', valor_total='120',
                                    quantidade='3', primeiro_vencimento='10/01/2026'))
        self.root = tk.Tk()
        self.erros = []
        self.root.report_callback_exception = lambda *erro: self.erros.append(erro)
        self.app = Aplicativo(self.root, self.b)
        self.esperar()

    def tearDown(self):
        self.app.fechar()
        self.tmp.cleanup()
        self.assertFalse(self.erros)

    def esperar(self, segundos=.7):
        fim = time.monotonic() + segundos
        while time.monotonic() < fim:
            self.root.update()
            time.sleep(.005)

    def janelas(self):
        """Janelas de verdade abertas, fora a névoa da transição e as dicas."""
        return [w for w in self.root.winfo_children() if isinstance(w, tk.Toplevel) and w.winfo_viewable()]

    def conferir_pagina(self):
        """A página voltou inteira e a névoa não ficou por cima."""
        self.assertIsNone(self.app.folha)
        self.assertTrue(self.app.pagina.winfo_viewable())
        self.assertIs(self.app.tela_visivel, self.app.pagina)
        self.assertEqual(self.app.pagina.winfo_height(), self.app.area_paginas.winfo_height())
        self.assertEqual(self.app.neblina.opacidade, 0)
        self.assertEqual(self.app.canvas.coords(self.app.page_id), [0, 0])

    def test_formulario_troca_a_pagina_e_voltar_devolve(self):
        self.app.compra(self.i); self.esperar()
        self.app.formulario_compra(self.i); self.esperar()
        self.assertIsInstance(self.app.folha, Folha)
        self.assertTrue(self.app.folha.winfo_viewable())
        self.assertFalse(self.app.pagina.winfo_viewable())
        self.assertFalse(self.janelas())
        self.assertIsNone(self.root.grab_current())
        self.app.voltar_tecla(); self.esperar()
        self.conferir_pagina()
        self.assertEqual(self.app.chave_tela, ('compra', self.i))

    def test_menu_continua_valendo_com_formulario_aberto(self):
        self.app.home(); self.esperar()
        self.app.nova_compra(); self.esperar(.02)  # troca no meio da transição
        self.app.campos['descricao'].insert(0, 'Rascunho')
        self.app.abrir_assinaturas(); self.esperar(1)
        self.assertEqual(self.app.chave_tela, 'assinaturas')
        self.conferir_pagina()
        self.app.nova_compra(); self.esperar()
        self.assertEqual(self.app.campos['descricao'].get(), 'Rascunho')
        self.app.home(); self.esperar(1)
        self.conferir_pagina()

    def test_formulario_aberto_durante_a_troca_de_pagina(self):
        self.app.home()
        self.app.nova_compra(); self.esperar(1)
        self.assertTrue(self.app.folha.winfo_viewable())
        self.assertFalse(self.app.pagina.winfo_viewable())
        self.assertEqual(self.app.neblina.opacidade, 0)
        self.app.sair_da_folha(); self.esperar()
        self.conferir_pagina()
        self.assertEqual(self.app.chave_tela, 'home')

    def test_edicao_abandonada_pode_ser_retomada(self):
        self.app.compra(self.i); self.esperar()
        self.app.formulario_compra(self.i); self.esperar()
        self.app.sair_da_folha(); self.esperar()
        self.assertIsNone(self.app.aviso)  # nada mudou, nada a avisar
        self.app.formulario_compra(self.i); self.esperar()
        self.app.campos['descricao'].insert(0, 'Nova ')
        self.app.inicio(); self.esperar(1)
        self.assertEqual(self.app.chave_tela, 'inicio')
        self.assertEqual(self.app.aviso.mensagem, 'Alterações não salvas')
        self.app.aviso.botao.invoke(); self.esperar()
        self.assertEqual(self.app.campos['descricao'].get(), 'Nova Mesa')
        self.app.salvar(); self.esperar(1)
        self.assertEqual(self.b.listar()[0]['descricao'], 'Nova Mesa')
        self.conferir_pagina()

    def test_edicao_retomada_e_abandonada_de_novo_ainda_avisa(self):
        self.app.formulario_compra(self.i); self.esperar()
        self.app.campos['descricao'].insert(0, 'Nova ')
        self.app.sair_da_folha(); self.esperar()
        self.app.aviso.botao.invoke(); self.esperar()
        self.app.sair_da_folha(); self.esperar()
        self.assertEqual(self.app.aviso.mensagem, 'Alterações não salvas')

    def test_pagamento_na_faixa_mostra_o_desconto_e_a_lista(self):
        self.app.home(); self.esperar()
        self.app.pagar_proxima(self.i); self.esperar()
        faixa = self.app.folha
        self.assertIsInstance(faixa, Faixa)
        self.assertTrue(self.app.pagina.winfo_viewable())
        self.assertEqual(self.app.pagina.winfo_height() + faixa.winfo_height(), self.app.area_paginas.winfo_height())
        valor = self.app.pagamento_valor
        valor.delete(0, 'end'); valor.insert(0, '999'); self.app.pagar()
        self.assertTrue(faixa.erro.winfo_manager())
        self.assertIs(self.app.folha, faixa)
        valor.delete(0, 'end'); valor.insert(0, '35'); valor.event_generate('<KeyRelease>', keysym='5'); self.root.update()
        self.assertIn('desconto de R$ 5,00', faixa.nota.cget('text'))
        self.app.pagar(); self.esperar(1)
        self.assertEqual(self.b.parcelas(self.i)[0]['valor_pago'], 3500)
        self.assertIn('com desconto de R$ 5,00', self.app.aviso.mensagem)
        self.conferir_pagina()

    def test_desfazer_na_parcela_pode_ser_refeito_igual(self):
        p = self.b.parcelas(self.i)[0]
        self.b.pagar(p['id'], '05/01/2026', '35')
        # O cartão chega depois do pagamento: desfazer leva o vencimento ao dia dele.
        cartao = self.b.cartoes.listar()[0]
        self.b.cartoes.salvar(cartao['nome'], cartao['cor'], cartao['id'], vencimento=20)
        with self.b.conexao:
            self.b.conexao.execute('UPDATE compras SET cartao_id=? WHERE id=?', (cartao['id'], self.i))
        antes = tuple(self.b.conexao.execute('SELECT * FROM parcelas WHERE id=?', (p['id'],)).fetchone())
        self.app.parcela(p['id']); self.esperar()
        self.app.desfazer(); self.esperar()
        self.assertIsNone(self.b.parcela(p['id'])['data_pagamento'])
        self.app.aviso.botao.invoke(); self.esperar()
        self.assertEqual(tuple(self.b.conexao.execute('SELECT * FROM parcelas WHERE id=?', (p['id'],)).fetchone()), antes)

    def test_informacoes_do_mes_acompanham_o_mes(self):
        self.app.home(); self.esperar()
        self.app.sobre_mes(); self.root.update()
        self.app.trocar_mes(1); self.root.update()
        proximo = self.app.mes
        self.assertIn(str(proximo.year), self.app.mensal_box.informacoes.titulo)
        self.app.sobre_mes(); self.root.update()
        self.assertIsNone(self.app.mensal_box.informacoes)

    def test_cartao_editado_pela_lista_volta_para_a_lista(self):
        self.app.home(); self.esperar()
        gerenciar_cartoes(self.app); self.esperar()
        cartao = self.b.cartoes.listar()[0]['id']
        for sair in (lambda: self.app.sair_da_folha(), lambda: self.app.folha.footer.winfo_children()[-1].invoke()):
            formulario_cartao(self.app, cartao, voltar=lambda: gerenciar_cartoes(self.app)); self.esperar()
            sair(); self.esperar()
            self.assertEqual(self.app.folha.title(), 'Seus cartões')
        self.app.sair_da_folha(); self.esperar(1)
        self.conferir_pagina()


if __name__ == '__main__':
    unittest.main()
