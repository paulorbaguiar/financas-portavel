"""Logo e abertura: geometria determinística, pouso no cabeçalho e integração com o app."""
import tempfile
import time
import unittest
from pathlib import Path

import logo
from abertura import Abertura, Marca, Pincel
from app import Aplicativo, tk
from material_ui import aplicar
from modelo import Banco
from movimento import esperar_movimento, palco


def medir(texto, tamanho):
    return len(texto) * tamanho * 0.5


class GeometriaTests(unittest.TestCase):
    def test_retangulo_respeita_caixa_e_gira(self):
        pontos = logo.retangulo(10, 20, 40, 20, 6)
        xs, ys = [p[0] for p in pontos], [p[1] for p in pontos]
        self.assertAlmostEqual(min(xs), -10, places=6)
        self.assertAlmostEqual(max(xs), 30, places=6)
        self.assertAlmostEqual(min(ys), 10, places=6)
        self.assertAlmostEqual(max(ys), 30, places=6)
        girado = logo.retangulo(0, 0, 40, 20, 0, angulo=90)
        self.assertAlmostEqual(max(p[0] for p in girado), 10, places=6)

    def test_logo_final_tem_placa_dois_cartoes_carteira_e_fecho(self):
        chaves = [f.chave for f in logo.marca(0, 0, 100)]
        self.assertEqual(chaves, ['placa', 'cartao-Lavanda', 'cartao-Rosa', 'carteira', 'fecho'])

    def test_quadro_e_deterministico(self):
        a = logo.Coreografia(800, 600, medir)
        b = logo.Coreografia(800, 600, medir)
        for t in (0.1, 0.7, 1.5, 2.4, 3.6):
            fa, fb = a.quadro(t), b.quadro(t)
            self.assertEqual([f.chave for f in fa], [f.chave for f in fb])
            self.assertEqual([f.pontos for f in fa], [f.pontos for f in fb])

    def test_abertura_curta_e_direta(self):
        self.assertLess(logo.DURACAO, 1.6)
        c = logo.Coreografia(800, 600, medir)
        # Já começa como placa (sem ponto minúsculo) e com os cartões guardados.
        inicio = {f.chave: f for f in c.quadro(0.0)}
        self.assertIn('placa', inicio)
        self.assertFalse(any(k.startswith('cartao-') for k in inicio))
        largura = lambda f: max(p[0] for p in f.pontos) - min(p[0] for p in f.pontos)
        self.assertGreater(largura(inicio['placa']), c.lado * 0.5)
        # Antes do voo, o logo completo e o nome com o ponto estão na tela.
        fim_cena = [f.chave for f in c.quadro(logo.FIM_CENA - 0.01)]
        for chave in ('placa', 'cartao-Lavanda', 'cartao-Rosa', 'carteira', 'fecho', 'ponto'):
            self.assertIn(chave, fim_cena)

    def test_pousa_exatamente_no_destino(self):
        destino = {'marca': (50, 30, 30), 'nome': (150, 40, 24)}
        c = logo.Coreografia(1200, 860, medir, destino=lambda: destino)
        formas = {f.chave: f for f in c.quadro(logo.DURACAO)}
        esperado = {f.chave: f for f in logo.marca(50, 30, 30)}
        for chave, forma in esperado.items():
            self.assertEqual(formas[chave].pontos, forma.pontos)
        self.assertEqual(formas['letra-0'].tamanho, 24)
        self.assertAlmostEqual(c.cortina(logo.DURACAO), 0.0)
        self.assertEqual(c.cortina(logo.FIM_CENA), 1.0)

    def test_png_do_logo(self):
        imagem = logo.logo_png(128)
        self.assertEqual(imagem.size, (128, 128))
        self.assertEqual(imagem.getpixel((64, 100))[3], 255)  # carteira opaca
        self.assertEqual(imagem.getpixel((0, 0))[3], 0)        # canto transparente


class AberturaTkTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        aplicar(self.root)
        self.root.movimento_reduzido = False
        self.root.geometry('900x640')
        self.erros = []
        self.root.report_callback_exception = lambda *e: self.erros.append(e)
        self.root.update()

    def tearDown(self):
        self.root.destroy()

    def test_toca_inteira_some_e_avisa(self):
        fim = []
        abertura = Abertura(self.root, ao_fim=lambda: fim.append(1))
        canvas = abertura.canvas
        self.assertTrue(canvas.winfo_exists())
        abertura.adiantar()
        self.assertTrue(esperar_movimento(self.root, limite=5))
        self.assertEqual(fim, [1])
        self.assertFalse(abertura.ativa)
        self.assertFalse(canvas.winfo_exists())
        self.assertFalse(self.erros)

    def test_adiantar_encurta(self):
        abertura = Abertura(self.root)
        inicio = time.perf_counter()
        self.root.update()
        abertura.adiantar()
        esperar_movimento(self.root, limite=5)
        self.assertLess(time.perf_counter() - inicio, logo.DURACAO - 0.4)

    def test_reduzir_movimento_pula(self):
        self.root.movimento_reduzido = True
        fim = []
        abertura = Abertura(self.root, ao_fim=lambda: fim.append(1))
        self.assertIsNone(abertura.canvas)
        self.assertEqual(fim, [1])

    def test_pincel_reusa_itens(self):
        canvas = tk.Canvas(self.root)
        pincel = Pincel(canvas)
        pincel.desenhar(logo.marca(50, 50, 40))
        antes = canvas.find_all()
        pincel.desenhar(logo.marca(60, 50, 44))
        self.assertEqual(canvas.find_all(), antes)

    def test_marca_clicavel(self):
        cliques = []
        marca = Marca(self.root, ao_clicar=lambda: cliques.append(1))
        marca.pack()
        self.root.update()
        marca.event_generate('<Button-1>', x=5, y=5)
        self.root.update()
        self.assertEqual(cliques, [1])


class AberturaNoAppTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.banco = Banco(Path(self.tmp.name) / 'teste.db')
        for i in range(3):
            self.banco.salvar(dict(descricao=f'Compra {i}', data_compra='01/01/2026', valor_base='90',
                                   valor_total='90', quantidade='3', primeiro_vencimento='10/01/2026'))
        self.root = tk.Tk()
        self.erros = []
        self.root.report_callback_exception = lambda *e: self.erros.append(e)

    def tearDown(self):
        self.app.fechar()
        self.tmp.cleanup()

    def test_cascata_espera_a_abertura_e_logo_pousa_no_cabecalho(self):
        self.app = Aplicativo(self.root, self.banco, abertura=True)
        self.root.movimento_reduzido = False
        for _ in range(20):
            self.root.update()
        self.assertTrue(self.app.abertura.ativa)
        self.assertIs(self.app.pagina_em_espera, self.app.pagina)
        destino = self.app.destino_abertura()
        self.assertEqual(destino['marca'][2], 30)
        self.assertEqual(destino['nome'][2], 24)
        self.app.abertura.adiantar()
        self.assertTrue(esperar_movimento(self.root, limite=6))
        self.assertFalse(self.app.abertura.ativa)
        self.assertIsNone(self.app.pagina_em_espera)
        self.assertNotIn(self.app.pagina, [w for w, _ in palco(self.root).fila])
        self.assertFalse(self.erros)

    def test_sem_abertura_por_padrao(self):
        self.app = Aplicativo(self.root, self.banco)
        self.assertIsNone(self.app.abertura)


if __name__ == '__main__':
    unittest.main()
