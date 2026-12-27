"""Motor de movimento: curvas, relógio único, molas, palco e saídas animadas."""
import tempfile
import time
import unittest
from pathlib import Path

import movimento as m
from app import Aplicativo, tk
from modelo import Banco
from material_ui import Button, aplicar, tintas


class CurvasTests(unittest.TestCase):
    def test_curvas_comecam_em_zero_e_terminam_em_um(self):
        for curva in (m.PADRAO, m.ENTRADA, m.SAIDA, m.SUAVE, m.MOLA, m.MOLA_FIRME, m.cubica, m.quartica):
            self.assertAlmostEqual(curva(0.0), 0.0, places=6)
            self.assertAlmostEqual(curva(1.0), 1.0, places=6)

    def test_mola_passa_do_destino_e_volta(self):
        valores = [m.MOLA(i/100) for i in range(101)]
        self.assertGreater(max(valores), 1.0)
        self.assertAlmostEqual(valores[-1], 1.0, places=6)

    def test_bezier_linear_e_identidade(self):
        linear = m.bezier(1/3, 1/3, 2/3, 2/3)
        for t in (0.1, 0.25, 0.5, 0.9):
            self.assertAlmostEqual(linear(t), t, places=4)

    def test_misturar_cores(self):
        self.assertEqual(m.misturar('#000000', '#ffffff', 0), '#000000')
        self.assertEqual(m.misturar('#000000', '#ffffff', 1), '#ffffff')
        self.assertEqual(m.misturar('#000000', '#ffffff', .5), '#808080')


class RelogioTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        aplicar(self.root)
        self.root.movimento_reduzido = False
        self.erros = []
        self.root.report_callback_exception = lambda *e: self.erros.append(e)

    def tearDown(self):
        self.root.destroy()

    def rodar(self, segundos):
        fim = time.perf_counter() + segundos
        while time.perf_counter() < fim:
            self.root.update()
            time.sleep(0.003)

    def test_um_relogio_para_varios_efeitos_e_parado_quando_ocioso(self):
        valores = {'a': [], 'b': []}
        m.tween(self.root, 0.08, valores['a'].append)
        m.tween(self.root, 0.12, valores['b'].append, atraso=0.02)
        self.assertEqual(len(m.relogio(self.root).tarefas), 2)
        self.assertTrue(m.esperar_movimento(self.root))
        self.assertEqual(valores['a'][-1], 1.0)
        self.assertEqual(valores['b'][-1], 1.0)
        self.assertIsNone(m.relogio(self.root).job)
        self.assertFalse(self.erros)

    def test_efeito_criado_no_meio_do_quadro_nao_abre_outro_relogio(self):
        relogio = m.relogio(self.root)
        agendados = []
        original = self.root.after
        def after(ms, func=None, *args):
            if func == relogio._bater:
                agendados.append(relogio.batendo)
            return original(ms, func, *args)
        self.root.after = after
        # Como uma lista entrando: cada fim de efeito dispara a mola de um botão.
        for _ in range(20):
            mola = m.Mola(self.root, 0, lambda v: None)
            m.depois(self.root, 0.01, lambda mola=mola: mola.ir(1))
        self.assertTrue(m.esperar_movimento(self.root))
        self.assertTrue(agendados)
        self.assertFalse(any(agendados))
        self.assertFalse(self.erros)

    def test_travada_nao_faz_o_movimento_saltar(self):
        valores = []
        m.tween(self.root, 0.4, valores.append, lambda t: t)
        self.rodar(0.05)
        antes = valores[-1]
        time.sleep(0.3)  # Montar uma tela inteira segura o Tk assim.
        quantos = len(valores)
        while len(valores) == quantos:
            self.root.update()
        self.assertLessEqual(valores[quantos] - antes, m.SALTO/0.4 + 1e-6)
        self.assertTrue(m.esperar_movimento(self.root))
        self.assertEqual(valores[-1], 1.0)

    def test_efeito_com_erro_nao_para_os_outros(self):
        valores = []
        def quebra(t):
            raise ValueError('falha proposital')
        m.tween(self.root, 0.05, quebra, imediato=False)
        m.tween(self.root, 0.08, valores.append)
        self.assertTrue(m.esperar_movimento(self.root))
        self.assertEqual(valores[-1], 1.0)
        self.assertEqual(len(self.erros), 1)

    def test_mola_redirecionada_mantem_velocidade_e_assenta(self):
        valores = []
        mola = m.Mola(self.root, 0, valores.append, rigidez=300, atrito=16)
        mola.ir(1)
        self.rodar(0.05)
        velocidade = mola.velocidade
        self.assertGreater(velocidade, 0)
        mola.ir(0)  # muda de ideia no meio: não zera a velocidade
        self.assertEqual(mola.velocidade, velocidade)
        self.assertTrue(m.esperar_movimento(self.root))
        self.assertEqual(valores[-1], 0.0)
        self.assertFalse(mola.ativa)

    def test_movimento_reduzido_pula_para_o_fim(self):
        self.root.movimento_reduzido = True
        valores = []
        fim = []
        m.tween(self.root, 1.0, valores.append, ao_fim=lambda: fim.append(True))
        self.assertEqual(valores, [1.0])
        self.assertEqual(fim, [True])
        self.assertFalse(m.relogio(self.root).tarefas)

    def test_widget_destruido_encerra_o_efeito(self):
        rotulo = tk.Label(self.root, text='x', fg='#ffffff', bg='#000000')
        rotulo.pack()
        m.surgir_texto([rotulo], atraso=0.05, duracao=0.3)
        rotulo.destroy()
        self.assertTrue(m.esperar_movimento(self.root))
        self.assertFalse(self.erros)

    def test_palco_segura_entrada_ate_revelar(self):
        pagina = tk.Frame(self.root)
        filho = tk.Frame(pagina)
        chamadas = []
        palco = m.palco(self.root)
        palco.ocultar(pagina)
        palco.entrar(filho, lambda atraso, ordem: chamadas.append((atraso, ordem)))
        self.root.update()
        self.assertEqual(chamadas, [])
        palco.revelar(pagina, atraso=0.05)
        self.assertEqual(chamadas, [(0.05, 0)])
        # Fora de uma troca, a entrada começa no próximo ciclo ocioso.
        outro = tk.Frame(self.root)
        palco.entrar(outro, lambda atraso, ordem: chamadas.append((atraso, ordem)))
        self.root.update()
        self.assertEqual(chamadas[-1], (0.0, 0))

    def test_botao_afunda_e_volta_ao_tamanho(self):
        botao = Button(self.root, 'Teste', lambda: None)
        botao.pack()
        self.root.update()
        largura = botao.bbox(botao.surface_item)[2] - botao.bbox(botao.surface_item)[0]
        botao.event_generate('<ButtonPress-1>', x=10, y=10)
        self.rodar(0.12)
        self.assertLess(botao.mola.valor, 1.0)
        afundado = botao.bbox(botao.surface_item)[2] - botao.bbox(botao.surface_item)[0]
        self.assertLess(afundado, largura)
        botao.event_generate('<ButtonRelease-1>', x=10, y=10)
        self.assertTrue(m.esperar_movimento(self.root))
        self.assertAlmostEqual(botao.escala_aplicada, botao.escala_alvo(), places=3)
        self.assertFalse(botao.find_withtag('onda'))
        self.assertFalse(self.erros)


class TransicaoComDeslizeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.banco = Banco(Path(self.tmp.name)/'teste.db')
        for i in range(4):
            self.banco.salvar(dict(descricao=f'Compra {i}', data_compra='01/01/2026',
                valor_base='90', valor_total='90', quantidade='3', primeiro_vencimento='10/01/2026'))
        self.root = tk.Tk()
        self.erros = []
        self.root.report_callback_exception = lambda *e: self.erros.append(e)
        self.app = Aplicativo(self.root, self.banco)
        self.root.movimento_reduzido = False
        self.root.update()

    def tearDown(self):
        self.app.fechar()
        self.tmp.cleanup()

    def test_direcoes(self):
        d = Aplicativo.direcao
        self.assertGreater(d('inicio', 'home')[0], 0)
        self.assertLess(d('assinaturas', 'inicio')[0], 0)
        self.assertGreater(d('home', ('compra', 1))[0], 0)
        self.assertLess(d(('compra', 1), 'home')[0], 0)
        self.assertEqual(d(('compra', 1), ('compra', 2))[0], 0)

    def test_pagina_desliza_e_pousa_na_origem_com_linhas_visiveis(self):
        self.app.home()
        deslocamentos = []
        limite = time.monotonic() + 3
        # Anota a cada quadro do relógio: numa máquina ocupada, um update() só atravessa o deslize inteiro.
        def anotar(agora):
            if self.app.tela_visivel is self.app.pagina:
                deslocamentos.append(self.app.canvas.coords(self.app.page_id)[0])
            return bool(self.app.transicao_job or self.app.preparando)
        m.relogio(self.root).adicionar(anotar)
        while time.monotonic() < limite and (self.app.transicao_job or self.app.preparando):
            self.root.update()
            time.sleep(0.004)
        self.assertTrue(any(x > 0 for x in deslocamentos))
        self.assertTrue(m.esperar_movimento(self.root))
        self.assertEqual(self.app.canvas.coords(self.app.page_id), [0., 0.])
        for linha in self.app.lista.itens.values():
            titulo = linha.grid_slaves(row=0, column=2)[0]
            self.assertEqual(titulo.cget('fg'), tintas(linha.cor_cartao).texto)
        self.assertFalse(self.erros)


if __name__ == '__main__':
    unittest.main()
