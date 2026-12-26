"""O dia do cartão manda nas compras dele; sem cartão, vale a data da própria compra."""
import sqlite3
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch
from app import Aplicativo, tk
from cartoes import fatura_sugerida, primeira_fatura
from cartoes_ui import formulario_cartao, gerenciar_cartoes
from modelo import Banco


class RegraTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.caminho = Path(self.tmp.name) / 'compras.sqlite3'
        self.b = Banco(self.caminho)
        self.cartao, self.outro = [c['id'] for c in self.b.cartoes.listar()][:2]
        self.campos = dict(descricao='Fone', data_compra='05/01/2026', valor_base='300', valor_total='330',
                           quantidade='3', primeiro_vencimento='20/01/2026')

    def tearDown(self):
        self.b.fechar()
        self.tmp.cleanup()

    def definir(self, dia, cartao=None):
        c = self.b.cartoes.obter(cartao or self.cartao)
        self.b.cartoes.salvar(c['nome'], c['cor'], c['id'], vencimento=dia)

    def compra(self, **campos):
        return self.b.salvar({**self.campos, 'cartao': self.cartao, **campos})

    def datas(self, i):
        return [p['vencimento'] for p in self.b.parcelas(i)]

    def primeiro(self, i):
        return next(c['primeiro_vencimento'] for c in self.b.listar() if c['id'] == i)

    def test_compra_nova_usa_o_dia_do_cartao(self):
        self.definir(10)
        i = self.compra()
        self.assertEqual(self.datas(i), ['2026-01-10', '2026-02-10', '2026-03-10'])
        self.assertEqual(self.primeiro(i), '2026-01-10')

    def test_sem_cartao_ou_cartao_sem_dia_usa_a_propria_data(self):
        self.definir(10)
        esperado = ['2026-01-20', '2026-02-20', '2026-03-20']
        self.assertEqual(self.datas(self.compra(cartao='')), esperado)
        self.assertEqual(self.datas(self.compra(cartao=self.outro)), esperado)

    def test_definir_e_mudar_o_dia_atualiza_so_as_abertas(self):
        i, livre, alheia = self.compra(), self.compra(cartao=''), self.compra(cartao=self.outro)
        p = self.b.parcelas(i)
        self.b.pagar(p[0]['id'], '20/01/2026', '110')
        paga = dict(self.b.parcelas(i)[0])
        valores = [(x['valor'], x['juros']) for x in p]
        for dia, resto in ((12, ['2026-02-12', '2026-03-12']), (31, ['2026-02-28', '2026-03-31'])):
            self.definir(dia)
            self.assertEqual(self.datas(i), ['2026-01-20'] + resto)
        self.assertEqual(dict(self.b.parcelas(i)[0]), paga)
        self.assertEqual([(x['valor'], x['juros']) for x in self.b.parcelas(i)], valores)
        for outra in (livre, alheia):
            self.assertEqual(self.datas(outra), ['2026-01-20', '2026-02-20', '2026-03-20'])

    def test_vencimento_antes_da_compra_vai_para_o_mes_seguinte(self):
        i = self.compra(data_compra='15/01/2026')
        self.definir(10)
        self.assertEqual(self.datas(i), ['2026-02-10', '2026-03-10', '2026-04-10'])
        # Reaplicar não empurra de novo.
        self.definir(10)
        self.assertEqual(self.datas(i)[0], '2026-02-10')

    def test_trocar_o_dia_e_voltar_restaura_as_datas(self):
        self.definir(28)
        i = self.compra(data_compra='10/01/2026', primeiro_vencimento='28/01/2026')
        antes = self.datas(i)
        for _ in range(2):
            self.definir(1)
            self.assertEqual(self.datas(i)[0], '2026-02-01')
            # Salvar a compra com a data empurrada na tela não apaga a escolha.
            self.b.salvar({**self.campos, 'data_compra': '10/01/2026', 'primeiro_vencimento': '01/02/2026'}, i)
            self.definir(28)
            self.assertEqual(self.datas(i), antes)
            self.assertEqual(self.primeiro(i), '2026-01-28')
        # Um mês escolhido depois passa a ser o novo ponto de partida.
        self.b.salvar({**self.campos, 'data_compra': '10/01/2026', 'primeiro_vencimento': '28/03/2026'}, i)
        self.definir(1); self.definir(28)
        self.assertEqual(self.primeiro(i), '2026-03-28')

    def test_primeira_paga_nao_empurra_as_outras(self):
        i = self.compra(data_compra='15/01/2026')
        self.b.pagar(self.b.parcelas(i)[0]['id'], '20/01/2026', '110')
        self.definir(10)
        self.assertEqual(self.datas(i), ['2026-01-20', '2026-02-10', '2026-03-10'])
        self.b.salvar({**self.campos, 'data_compra': '15/01/2026', 'descricao': 'Fone novo', 'quantidade': '4'}, i)
        self.assertEqual(self.datas(i), ['2026-01-20', '2026-02-10', '2026-03-10', '2026-04-10'])

    def test_trocar_e_tirar_o_cartao(self):
        self.definir(10); self.definir(25, self.outro)
        i = self.compra()
        base = {**self.campos, 'primeiro_vencimento': '10/01/2026'}
        self.b.salvar({**base, 'cartao': self.outro}, i)
        self.assertEqual(self.datas(i), ['2026-01-25', '2026-02-25', '2026-03-25'])
        self.b.salvar({**base, 'cartao': '', 'primeiro_vencimento': '18/01/2026'}, i)
        self.assertEqual(self.datas(i), ['2026-01-18', '2026-02-18', '2026-03-18'])

    def test_canceladas_e_exclusao_do_cartao_mantem_datas(self):
        cancelada, i = self.compra(), self.compra()
        self.b.cancelar(cancelada)
        self.definir(10)
        self.assertEqual(self.datas(cancelada)[0], '2026-01-20')
        self.b.cartoes.excluir(self.cartao)
        self.assertEqual(self.datas(i), ['2026-01-10', '2026-02-10', '2026-03-10'])

    def test_parcela_avulsa_segue_o_cartao(self):
        self.definir(10)
        i = self.compra()
        p = self.b.parcelas(i)[1]
        with self.assertRaisesRegex(ValueError, 'cartão Cartão 1'):
            self.b.vencimento(p['id'], '15/02/2026')
        self.b.pagar(p['id'], '20/01/2026', '110')
        self.definir(12)
        self.assertEqual(self.datas(i)[1], '2026-02-10')
        self.b.desfazer(p['id'])
        self.assertEqual(self.datas(i)[1], '2026-02-12')

    def test_validacao_e_dia_preservado(self):
        for dia in (0, 32, 'x'):
            with self.subTest(dia=dia), self.assertRaises(ValueError):
                self.definir(dia)
        self.definir(10)
        self.b.cartoes.salvar('Nubank', 'Menta', self.cartao)
        self.assertEqual(self.b.cartoes.obter(self.cartao)['vencimento'], 10)
        i = self.compra()
        self.definir('')
        self.assertEqual(self.datas(i)[0], '2026-01-10')

    def test_impacto_nao_grava(self):
        futuro = date.today().replace(day=1) + timedelta(days=62)
        i = self.compra(primeiro_vencimento=futuro.replace(day=20).strftime('%d/%m/%Y'))
        antes = self.datas(i)
        self.assertEqual(self.b.cartoes.impacto(self.cartao, 10), dict(compras=1, parcelas=3, vencidas=0))
        self.assertEqual(self.b.cartoes.impacto(self.cartao, 20)['parcelas'], 0)
        self.assertEqual(self.datas(i), antes)

    def test_banco_existente_abre_sem_mudar_datas(self):
        i = self.compra()
        antes = self.datas(i)
        self.b.fechar()
        with sqlite3.connect(self.caminho) as c:
            c.executescript('''CREATE TABLE antiga AS SELECT id,nome,cor,ordem FROM cartoes; PRAGMA foreign_keys=OFF;
                DROP TABLE cartoes; CREATE TABLE cartoes (id INTEGER PRIMARY KEY, nome TEXT NOT NULL, cor TEXT NOT NULL,
                ordem INTEGER NOT NULL DEFAULT 0); INSERT INTO cartoes SELECT * FROM antiga; DROP TABLE antiga;''')
        c.close()
        self.b = Banco(self.caminho)
        self.assertIsNone(self.b.cartoes.obter(self.cartao)['vencimento'])
        self.assertEqual(self.datas(i), antes)

    def test_mes_da_fatura(self):
        self.assertEqual(fatura_sugerida(date(2026, 12, 22), 10), date(2027, 1, 10))
        self.assertEqual(fatura_sugerida(date(2026, 1, 30), 31), date(2026, 1, 31))
        self.assertEqual(primeira_fatura(date(2026, 1, 15), date(2026, 1, 20), 10), date(2026, 2, 10))
        self.assertEqual(primeira_fatura(date(2026, 1, 15), date(2026, 3, 1), 10), date(2026, 3, 10))


class TelaTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.b = Banco(Path(self.tmp.name) / 'compras.sqlite3')
        c = self.b.cartoes.listar()[0]
        self.cartao = c['id']
        self.b.cartoes.salvar('Nubank', c['cor'], c['id'], vencimento=10)
        self.root = tk.Tk()
        self.erros = []
        self.root.report_callback_exception = lambda *erro: self.erros.append(erro)
        self.app = Aplicativo(self.root, self.b)
        self.root.update()

    def tearDown(self):
        self.app.fechar()
        self.tmp.cleanup()
        self.assertFalse(self.erros)

    def descendentes(self, w):
        for filho in w.winfo_children():
            yield filho
            yield from self.descendentes(filho)

    def textos(self, w):
        return [str(f.cget('text')) for f in self.descendentes(w) if f.winfo_class() == 'TLabel']

    def escolher(self, combo, indice):
        combo.current(indice); combo.event_generate('<<ComboboxSelected>>'); self.root.update()

    def preencher(self):
        for chave, valor in dict(descricao='Mesa', valor_base='300', quantidade='2').items():
            self.app.campos[chave].delete(0, 'end'); self.app.campos[chave].insert(0, valor)

    def test_formulario_da_compra_segue_o_cartao(self):
        self.app.nova_compra(); self.root.update()
        campos = self.app.campos
        venc = campos['primeiro_vencimento']
        self.assertEqual(str(venc.dia.cget('state')), 'readonly')
        self.escolher(campos['cartao'].combo, 1)
        sugerida = fatura_sugerida(date.today(), 10)
        self.assertEqual(venc.get(), sugerida.strftime('%d/%m/%Y'))
        self.assertEqual(str(venc.dia.cget('state')), 'disabled')
        # Outro mês escolhido fica, com o dia do cartão.
        venc.ano.set(str(date.today().year + 1)); self.escolher(venc.mes, 5)
        self.assertEqual(venc.get(), f'10/06/{date.today().year + 1}')
        self.escolher(campos['cartao'].combo, 0)
        self.assertEqual(str(venc.dia.cget('state')), 'readonly')
        self.escolher(campos['cartao'].combo, 1)
        self.preencher(); self.app.salvar(); self.root.update()
        c = self.b.listar()[0]
        self.assertEqual((c['primeiro_vencimento'], c['cartao_id']), (f'{date.today().year + 1}-06-10', self.cartao))
        self.app.parcela(self.b.parcelas(c['id'])[0]['id']); self.root.update()
        self.assertIn('O dia 10 vem do cartão Nubank.', self.textos(self.app.page))

    def test_edicao_com_a_primeira_paga_mostra_o_dia_do_cartao(self):
        i = self.b.salvar(dict(descricao='Monitor', data_compra='04/09/2026', valor_base='300', valor_total='',
            quantidade='3', primeiro_vencimento='28/09/2026'))
        self.b.pagar(self.b.parcelas(i)[0]['id'], '25/09/2026', '100')
        self.app.formulario_compra(i); self.root.update()
        campos = self.app.campos
        venc = campos['primeiro_vencimento']
        self.escolher(campos['cartao'].combo, 1)
        self.assertEqual(venc.get(), '10/09/2026')
        self.escolher(campos['cartao'].combo, 0)
        self.assertEqual(venc.get(), '28/09/2026')
        self.escolher(campos['cartao'].combo, 1)
        self.app.salvar(); self.root.update()
        self.assertEqual([p['vencimento'] for p in self.b.parcelas(i)], ['2026-09-28', '2026-10-10', '2026-11-10'])
        self.assertEqual(self.b.listar()[0]['primeiro_vencimento'], '2026-09-28')
        self.app.formulario_compra(i); self.root.update()
        self.assertEqual(self.app.campos['primeiro_vencimento'].get(), '10/09/2026')

    def test_edicao_tirando_o_cartao_volta_a_data_escolhida(self):
        i = self.b.salvar(dict(descricao='Livro', data_compra='15/09/2026', valor_base='300', valor_total='',
            quantidade='3', primeiro_vencimento='28/09/2026'))
        self.app.formulario_compra(i); self.root.update()
        self.escolher(self.app.campos['cartao'].combo, 1)
        self.assertEqual(self.app.campos['primeiro_vencimento'].get(), '10/10/2026')
        self.escolher(self.app.campos['cartao'].combo, 0)
        self.assertEqual(self.app.campos['primeiro_vencimento'].get(), '28/09/2026')

    def test_mudar_o_dia_no_cartao_confirma_e_guarda_copia(self):
        ano = date.today().year + 1
        i = self.b.salvar(dict(descricao='Fone', data_compra='01/01/2026', valor_base='300', valor_total='',
            quantidade='2', primeiro_vencimento=f'10/03/{ano}', cartao=self.cartao))
        for resposta, dia in ((False, 10), (True, 15)):
            formulario_cartao(self.app, self.cartao); self.root.update()
            combo = next(w for w in self.descendentes(self.app.folha.body) if w.winfo_class() == 'TCombobox')
            self.assertEqual(combo.get(), '10')
            self.escolher(combo, 15)
            with patch('avisos.messagebox.askyesno', return_value=resposta) as pergunta:
                self.app.folha.footer.winfo_children()[-1].invoke()
            self.assertIn('2 parcelas em aberto de 1 compra passam para o dia 15', pergunta.call_args.args[1])
            self.assertEqual(self.b.parcelas(i)[0]['vencimento'], f'{ano}-03-{dia}')
        self.assertEqual(len(list((Path(self.tmp.name) / 'backups').glob('antes-vencimento-*'))), 1)

    def test_seus_cartoes_mostra_o_dia(self):
        gerenciar_cartoes(self.app); self.root.update()
        textos = self.textos(self.app.folha.body)
        self.assertIn('Vence dia 10', textos)
        self.assertEqual(textos.count('Sem vencimento'), 3)


if __name__ == '__main__':
    unittest.main()
