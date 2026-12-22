"""A cor e o ícone da compra na faixa, nas parcelinhas e no histórico; janela estreita e atalhos."""
import unittest
from datetime import date
from types import SimpleNamespace
from acentos import CORES, tinta, viva
from app import Aplicativo, quando, tk
from identidade_ui import Faixa
from material_ui import BG
from modelo import Banco
from movimento import esperar_movimento
from resumo import meses_por_compra, panorama


def luminancia(cor):
    canais = [int(cor[i:i+2], 16)/255 for i in (1, 3, 5)]
    return sum((v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4)*p for v, p in zip(canais, (.2126, .7152, .0722)))


def contraste(a, b):
    a, b = sorted((luminancia(a), luminancia(b)))
    return (b+.05)/(a+.05)


class IdentidadeTests(unittest.TestCase):
    def setUp(self):
        self.banco = Banco(':memory:')
        hoje = date.today()
        self.mes = hoje.replace(day=1)
        base = dict(data_compra=self.mes.strftime('%d/%m/%Y'), primeiro_vencimento=self.mes.strftime('%d/%m/%Y'))
        self.maior = self.banco.salvar({**base, 'descricao': 'Notebook', 'valor_base': '900', 'valor_total': '900',
                                        'quantidade': '3', 'accent': 'Azul-tinta', 'icone': 'device-laptop'})
        self.menor = self.banco.salvar({**base, 'descricao': 'Tênis', 'valor_base': '100', 'valor_total': '100',
                                        'quantidade': '2', 'accent': 'Coral', 'icone': 'shoe'})
        self.root = tk.Tk()
        self.root.geometry('1200x860')
        self.erros = []
        self.root.report_callback_exception = lambda *erro: self.erros.append(erro)
        self.app = Aplicativo(self.root, self.banco)
        self.root.update()

    def tearDown(self):
        self.root.update_idletasks()
        self.app.fechar()
        self.assertFalse(self.erros)

    def card(self):
        return next(w for w in self.app.page.winfo_children() if getattr(w, 'faixa', None))

    def test_toda_cor_aparece_no_fundo_e_aceita_texto(self):
        for nome in CORES:
            # Toda superfície colorida leva ícone, inicial ou nome; o texto é que cumpre 4,5.
            self.assertGreaterEqual(contraste(viva(nome), BG), 2.2, nome)
            self.assertGreaterEqual(contraste(viva(nome), tinta(viva(nome))), 4.5, nome)

    def test_faixa_soma_o_valor_do_card_e_apaga_as_pagas(self):
        self.assertEqual([i['nome'] for i in self.card().faixa.itens], ['Notebook', 'Tênis'])
        self.assertEqual(self.card().valor_final, 'R$ 350,00')
        p = self.banco.parcelas(self.maior)[0]
        self.banco.pagar(p['id'], self.mes.strftime('%d/%m/%Y'), '300')
        self.app.inicio(); self.root.update()
        self.assertEqual(self.card().valor_final, 'R$ 50,00')
        abertas = sum(i['valor'] for i in self.card().faixa.itens if not i['paga'])
        self.assertEqual(abertas, 5000)

    def test_apontar_e_clicar_na_faixa(self):
        esperar_movimento(self.root)
        card = self.card()
        x1, x2, y, _ = card.faixa.areas[0]
        card.faixa.apontar(card.faixa.em((x1+x2)/2, y+5))
        self.assertIn('Notebook', card.legenda)
        card.faixa.apontar(None)
        self.assertNotIn('Notebook', card.legenda)
        card.faixa.clicar(SimpleNamespace(x=(x1+x2)/2, y=y+5))
        self.assertEqual(self.app.chave_tela, ('parcela', self.banco.parcelas(self.maior)[0]['id']))

    def test_larguras_preenchem_a_faixa_com_valores_extremos(self):
        canvas = tk.Canvas(self.root)
        for valores in ([1], [99999999999, 1, 1], [5]*9, [10**9]+[1]*40):
            faixa = Faixa(canvas, [dict(nome=str(n), valor=v, cor='#ffffff', detalhe='', abrir=None)
                                   for n, v in enumerate(valores)], lambda item: None)
            larguras = faixa.larguras(400)
            self.assertLessEqual(len(larguras), Faixa.MAXIMO)
            self.assertAlmostEqual(sum(larguras) + 3*(len(larguras)-1), 400)
            self.assertGreaterEqual(min(larguras), 11.99)
            self.assertEqual(sum(i['valor'] for i in faixa.itens), sum(valores))

    def test_historico_bate_com_o_panorama_e_troca_de_mes(self):
        self.banco.pagar(self.banco.parcelas(self.menor)[0]['id'], self.mes.strftime('%d/%m/%Y'), '45')
        meses = meses_por_compra(self.banco, self.mes)
        linhas, _, do_mes = panorama(self.banco, self.mes)
        self.assertEqual([(m['mes'], m['contratado'], m['pago']) for m in meses[:6]], linhas)
        self.assertEqual(meses[5]['aberto'], do_mes)
        for m in meses:
            self.assertEqual(m['aberto'], sum(p['aberto'] for p in m['partes']))
            self.assertEqual(m['pago'], sum(p['pago'] for p in m['partes']))
        grafico = self.app.pagina.historico
        grafico.clicar(SimpleNamespace(x=grafico.winfo_width()/12*6.5))
        self.root.update()
        self.assertEqual(self.app.periodo_inicio.isoformat()[:7], meses[6]['mes'])

    def test_janela_estreita_esconde_secundarias_e_devolve(self):
        self.app.home(); esperar_movimento(self.root)
        linha = self.app.lista.itens[self.maior]
        for largura, visiveis in ((1200, {1, 4, 5}), (800, {1, 5}), (680, {1}), (1200, {1, 4, 5})):
            self.root.geometry(f'{largura}x700'); self.root.update(); esperar_movimento(self.root)
            self.assertEqual({c for c in (1, 4, 5) if linha.grid_slaves(row=0, column=c)}, visiveis)
            self.assertLessEqual(linha.abrir.winfo_rootx()+linha.abrir.winfo_width(),
                                 self.root.winfo_rootx()+self.root.winfo_width())
            self.assertGreater(linha.grid_slaves(row=0, column=2)[0].winfo_width(), 120)

    def test_prazo_em_palavras(self):
        hoje = date(2026, 12, 22)
        for dia, texto in (('2026-12-22', 'Hoje'), ('2026-12-23', 'Amanhã'), ('2026-12-27', 'Em 5 dias'),
                           ('2026-12-21', 'Vencida há 1 dia'), ('2026-12-12', 'Vencida há 10 dias'), ('2027-02-01', '')):
            self.assertEqual(quando(dia, hoje), texto)

    def test_atalhos_trocam_de_secao_e_esc_volta(self):
        self.root.focus_force(); self.root.update()
        self.root.event_generate('<Control-Key-2>'); self.root.update()
        self.assertEqual(self.app.chave_tela, 'home')
        self.app.compra(self.maior); self.root.update()
        self.app.voltar_tecla(); self.root.update()
        self.assertEqual(self.app.chave_tela, 'home')

    def test_paleta_escolhe_pela_cor_e_pinta_a_previa_do_icone(self):
        self.app.formulario_compra(self.maior); self.root.update()
        campo, icone = self.app.campos['accent'], self.app.campos['icone']
        self.assertEqual(icone.cor, viva('Azul-tinta'))
        campo.clicar(SimpleNamespace(x=campo.PASSO*1.5, y=campo.PASSO*.5))
        self.assertEqual(campo.get(), list(CORES)[1])
        self.assertEqual(icone.cor, viva(list(CORES)[1]))
        self.app.fechar_popup()


if __name__ == '__main__':
    unittest.main()
