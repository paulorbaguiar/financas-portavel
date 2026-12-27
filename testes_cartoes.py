"""Cartões: cadastro, vínculo opcional e modo cartão nas duas seções."""
import tempfile
import time
import unittest
from pathlib import Path
from app import Aplicativo, tk
from modelo import Banco
from movimento import esperar_movimento
from assinaturas import Assinaturas
from cartoes import Cartoes, CORES_CARTAO
from cartoes_ui import Carrossel, AlternadorModo, CampoCartao


class CadastroCartoesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.caminho = Path(self.tmp.name) / 'compras.sqlite3'
        self.banco = Banco(self.caminho)
        self.compra = dict(descricao='Fone', data_compra='01/11/2026', valor_base='300', valor_total='',
                           quantidade='3', primeiro_vencimento='10/12/2026')

    def tearDown(self):
        self.banco.fechar()
        self.tmp.cleanup()

    def test_quatro_cartoes_iniciais_uma_unica_vez(self):
        cartoes = self.banco.cartoes.listar()
        self.assertEqual([c['nome'] for c in cartoes], ['Cartão 1', 'Cartão 2', 'Cartão 3', 'Cartão 4'])
        self.assertEqual(len({c['cor'] for c in cartoes}), 4)
        self.assertTrue(all(c['cor'] in CORES_CARTAO for c in cartoes))
        self.banco.cartoes.excluir(cartoes[0]['id'])
        self.banco.fechar()
        self.banco = Banco(self.caminho)
        self.assertEqual(len(self.banco.cartoes.listar()), 3)

    def test_cartao_opcional_na_compra(self):
        sem = self.banco.salvar(self.compra)
        cartao = self.banco.cartoes.listar()[1]['id']
        com = self.banco.salvar({**self.compra, 'cartao': str(cartao)})
        registros = {c['id']: c for c in self.banco.listar()}
        self.assertIsNone(registros[sem]['cartao_id'])
        self.assertEqual(registros[com]['cartao_id'], cartao)
        self.banco.salvar({**self.compra, 'cartao': ''}, com)
        self.assertIsNone(self.banco.listar()[0]['cartao_id'])
        with self.assertRaises(ValueError):
            self.banco.salvar({**self.compra, 'cartao': '9999'})

    def test_editar_sem_o_campo_preserva_cartao(self):
        cartao = self.banco.cartoes.listar()[0]['id']
        i = self.banco.salvar({**self.compra, 'cartao': str(cartao)})
        self.banco.salvar({**self.compra, 'descricao': 'Fone novo'}, i)
        self.assertEqual(self.banco.listar()[0]['cartao_id'], cartao)

    def test_excluir_cartao_mantem_compras_e_assinaturas(self):
        assinaturas = Assinaturas(self.banco.conexao)
        cartao = self.banco.cartoes.listar()[2]['id']
        compra = self.banco.salvar({**self.compra, 'cartao': cartao})
        assinatura = assinaturas.salvar(dict(nome='Música', valor='21,90', tipo='Mensal', dia='5',
                                             inicio='11/2026', cartao=str(cartao)))
        self.assertEqual(self.banco.cartoes.uso(cartao), (1, 1))
        self.banco.cartoes.excluir(cartao)
        self.assertIsNone(self.banco.listar()[0]['cartao_id'])
        self.assertIsNone(assinaturas.obter(assinatura)['cartao_id'])
        self.assertEqual(self.banco.listar()[0]['id'], compra)

    def test_validacao_de_nome_e_cor(self):
        cartoes = self.banco.cartoes
        for nome, cor in (('', 'Menta'), ('x' * 41, 'Menta'), ('Nubank', 'Neon')):
            with self.subTest(nome=nome, cor=cor), self.assertRaises(ValueError):
                cartoes.salvar(nome, cor)
        novo = cartoes.salvar('  Viagens  ', 'Coral')
        self.assertEqual(cartoes.obter(novo)['nome'], 'Viagens')
        self.assertEqual(cartoes.listar()[-1]['id'], novo)
        cartoes.salvar('Viagens 2', 'Areia', novo)
        self.assertEqual(cartoes.obter(novo)['cor'], 'Areia')

    def test_banco_antigo_ganha_colunas(self):
        import sqlite3
        caminho = Path(self.tmp.name) / 'antigo.sqlite3'
        with sqlite3.connect(caminho) as antigo:
            antigo.execute('''CREATE TABLE assinaturas (id INTEGER PRIMARY KEY, nome TEXT NOT NULL,
                valor INTEGER NOT NULL, tipo TEXT NOT NULL, dia INTEGER NOT NULL, inicio TEXT NOT NULL,
                descricao TEXT NOT NULL DEFAULT '', prioridade TEXT NOT NULL DEFAULT '', ativa INTEGER NOT NULL DEFAULT 1)''')
            antigo.execute("INSERT INTO assinaturas(nome,valor,tipo,dia,inicio) VALUES('Nuvem',990,'Mensal',3,'2026-01-01')")
        banco = Banco(caminho)
        try:
            assinaturas = Assinaturas(banco.conexao)
            self.assertIsNone(assinaturas.listar()[0]['cartao_id'])
            self.assertEqual(len(Cartoes(banco.conexao).listar()), 4)
        finally:
            banco.fechar()


class ModoCartaoTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.banco = Banco(Path(self.tmp.name) / 'compras.sqlite3')
        self.cartoes = [c['id'] for c in self.banco.cartoes.listar()]
        self.compras = {}
        for nome, cartao in (('Notebook', 0), ('Geladeira', 0), ('Tênis', 1), ('Cadeira', None)):
            self.compras[nome] = self.banco.salvar(dict(
                descricao=nome, data_compra='01/11/2026', valor_base='600', valor_total='', quantidade='3',
                primeiro_vencimento='10/12/2026', cartao='' if cartao is None else str(self.cartoes[cartao])))
        assinaturas = Assinaturas(self.banco.conexao)
        assinaturas.salvar(dict(nome='Música', valor='21,90', tipo='Mensal', dia='5', inicio='11/2026',
                                cartao=str(self.cartoes[3])))
        self.root = tk.Tk()
        self.erros = []
        self.root.report_callback_exception = lambda *erro: self.erros.append(erro)
        self.app = Aplicativo(self.root, self.banco)
        self.root.update()

    def tearDown(self):
        self.app.fechar()
        self.tmp.cleanup()

    def esperar(self, segundos):
        limite = time.monotonic() + segundos
        while time.monotonic() < limite:
            self.root.update()
            time.sleep(.005)

    def alternador(self):
        def procurar(widget):
            for filho in widget.winfo_children():
                if isinstance(filho, AlternadorModo):
                    return filho
                achado = procurar(filho)
                if achado:
                    return achado
        return procurar(self.app.page)

    def clicar(self, widget, x, y):
        widget.event_generate('<ButtonPress-1>', x=x, y=y)
        widget.event_generate('<ButtonRelease-1>', x=x, y=y)

    def test_alternar_para_cartoes_agrupa_compras(self):
        self.app.home(); self.esperar(.8)
        self.assertIsNotNone(self.app.lista)
        alternador = self.alternador()
        self.clicar(alternador, 200, 24)
        self.esperar(1.6)
        carrossel = self.app.carrossel_compras
        self.assertIsInstance(carrossel, Carrossel)
        chaves = [g['chave'] for g in carrossel.grupos]
        self.assertEqual(chaves, [('cartao', i) for i in self.cartoes] + ['sem', 'novo'])
        nomes = {g['chave']: [i['titulo'] for i in g['itens']] for g in carrossel.grupos}
        self.assertEqual(sorted(nomes[('cartao', self.cartoes[0])]), ['Geladeira', 'Notebook'])
        self.assertEqual(nomes['sem'], ['Cadeira'])
        # Entrada terminou: cartões parados e itens do primeiro cartão visíveis.
        self.assertIsNone(carrossel.job)
        self.assertEqual(len([l for l in carrossel.linhas if l['saida'] is None]), 2)
        self.assertEqual(self.app.preferencias['modo_compras'], 'cartao')
        self.assertFalse(self.erros)

    def test_navegar_no_meio_da_troca_de_modo_nao_deixa_conteudo_antigo(self):
        self.app.home()
        self.assertTrue(esperar_movimento(self.root))
        self.clicar(self.alternador(), 200, 24)
        self.root.update()
        self.assertIsNotNone(self.app.troca_modo)
        self.app.inicio(); self.esperar(.8)
        self.assertEqual(self.app.veu.opacidade, 0)
        self.app.home(); self.esperar(1.2)
        self.assertIsInstance(self.app.carrossel_compras, Carrossel)
        self.assertIsNone(self.app.lista)
        # Clicar duas vezes seguidas fica com o último pedido.
        self.clicar(self.alternador(), 40, 24); self.esperar(.04)
        self.clicar(self.alternador(), 200, 24); self.esperar(1)
        self.assertIsNotNone(self.app.carrossel_compras)
        self.assertEqual(self.app.preferencias['modo_compras'], 'cartao')
        self.assertEqual(self.app.veu.opacidade, 0)
        self.assertFalse(self.erros)

    def test_carrossel_troca_cartao_e_abre_compra(self):
        self.app.preferencias['modo_compras'] = 'cartao'
        self.app.home(); self.esperar(1.6)
        carrossel = self.app.carrossel_compras
        carrossel.ir_para(carrossel.indice + 1)
        self.esperar(1.2)
        self.assertEqual(carrossel.indice, 1)
        self.assertEqual(self.app.cartao_ativo['compras'], ('cartao', self.cartoes[1]))
        ativas = [l for l in carrossel.linhas if l['saida'] is None]
        self.assertEqual([l['item']['titulo'] for l in ativas], ['Tênis'])
        self.assertEqual(len(carrossel.linhas), 1)
        tipo, (x1, y1, x2, y2), _ = next(a for a in carrossel.alvos if a[0] == 'linha')
        self.clicar(carrossel, int((x1 + x2) / 2), int((y1 + y2) / 2))
        self.esperar(.8)
        self.assertEqual(self.app.chave_tela, ('compra', self.compras['Tênis']))
        # Voltar mantém o modo e o cartão escolhido.
        self.app.home(); self.esperar(1.2)
        self.assertEqual(self.app.carrossel_compras.indice, 1)
        self.assertFalse(self.erros)

    def test_arrastar_e_limites(self):
        self.app.preferencias['modo_compras'] = 'cartao'
        self.app.home(); self.esperar(1.6)
        carrossel = self.app.carrossel_compras
        y = int(carrossel.faixa()[0])
        carrossel.event_generate('<ButtonPress-1>', x=700, y=y)
        for x in range(700, 380, -40):
            carrossel.event_generate('<B1-Motion>', x=x, y=y)
            self.root.update()
        carrossel.event_generate('<ButtonRelease-1>', x=380, y=y)
        self.esperar(1)
        self.assertGreaterEqual(carrossel.indice, 1)
        for _ in range(10):
            carrossel.ir_para(carrossel.indice + 1)
        self.esperar(1)
        self.assertEqual(carrossel.indice, len(carrossel.grupos) - 1)
        self.assertEqual(carrossel.pos, float(carrossel.indice))
        self.assertFalse(self.erros)

    def test_vao_igual_entre_cartoes_e_setas_livres(self):
        self.app.preferencias['modo_compras'] = 'cartao'
        self.app.home(); self.esperar(1.6)
        carrossel = self.app.carrossel_compras
        _, cartao, _, passo = carrossel.medidas()
        borda = lambda d: cartao * carrossel.escala(d) / 2
        vaos = [carrossel.deslocamento(d + 1, cartao) - carrossel.deslocamento(d, cartao) - borda(d) - borda(d + 1)
                for d in range(3)]
        for vao in vaos:
            self.assertAlmostEqual(vao, carrossel.VAO, places=6)
        self.assertAlmostEqual(passo, carrossel.deslocamento(1, cartao))
        self.assertAlmostEqual(carrossel.deslocamento(-1.5, cartao), -carrossel.deslocamento(1.5, cartao))
        largura = carrossel.winfo_width()
        vizinho = largura / 2 - passo - borda(1)
        self.assertGreaterEqual(vizinho, carrossel.MARGEM_SETA - 1)

    def test_nome_longo_nao_encosta_no_valor(self):
        from cartoes_ui import nome_que_cabe
        nome, fonte = nome_que_cabe(self.root, 'Bradesco Amazon Prime Platinum Internacional', 150, 19)
        self.assertTrue(nome.endswith('…'))
        self.assertLessEqual(fonte.measure(nome), 150)
        nome, _ = nome_que_cabe(self.root, 'Inter', 150, 19)
        self.assertEqual(nome, 'Inter')

    def test_assinaturas_tem_modo_proprio(self):
        self.app.preferencias['modo_compras'] = 'cartao'
        self.app.abrir_assinaturas(); self.esperar(.8)
        self.assertEqual(self.app.modo('assinaturas'), 'lista')
        self.assertEqual(len(self.app.tela_assinaturas.lista.itens), 1)
        self.app.definir_modo('assinaturas', 'cartao',
                              lambda: self.app.tela_assinaturas.conteudo(self.app.tela_assinaturas.lista.master))
        self.esperar(1.6)
        carrosseis = [w for w in self.app.tela_assinaturas.lista.master.winfo_children() if isinstance(w, Carrossel)]
        self.assertEqual(len(carrosseis), 1)
        grupos = carrosseis[0].grupos
        self.assertNotIn('sem', [g['chave'] for g in grupos])
        musica = next(g for g in grupos if g['chave'] == ('cartao', self.cartoes[3]))
        self.assertEqual([i['titulo'] for i in musica['itens']], ['Música'])
        self.assertEqual(musica['valor'], 'R$ 21,90')
        self.assertFalse(self.erros)

    def test_movimento_reduzido_desenha_estado_final(self):
        self.root.movimento_reduzido = True
        self.app.preferencias['modo_compras'] = 'cartao'
        self.app.home(); self.esperar(.5)
        carrossel = self.app.carrossel_compras
        carrossel.ir_para(2)
        self.esperar(.1)
        self.assertEqual(carrossel.pos, 2.0)
        self.assertIsNone(carrossel.job)
        self.assertFalse(self.erros)

    def test_formulario_de_compra_tem_cartao(self):
        self.app.nova_compra(); self.esperar(.3)
        campo = self.app.campos['cartao']
        self.assertIsInstance(campo, CampoCartao)
        self.assertEqual(campo.get(), '')
        campo.combo.current(2)
        self.assertEqual(campo.get(), str(self.cartoes[1]))
        for chave, valor in dict(descricao='Mesa', valor_base='300', quantidade='2').items():
            self.app.campos[chave].delete(0, 'end')
            self.app.campos[chave].insert(0, valor)
        self.app.salvar(); self.esperar(.3)
        mesa = next(c for c in self.banco.listar() if c['descricao'] == 'Mesa')
        self.assertEqual(mesa['cartao_id'], self.cartoes[1])
        self.assertFalse(self.erros)

    def test_cadastrar_cartao_pelo_carrossel(self):
        self.app.preferencias['modo_compras'] = 'cartao'
        self.app.home(); self.esperar(1.2)
        carrossel = self.app.carrossel_compras
        carrossel.ir_para(len(carrossel.grupos) - 1); self.esperar(.8)
        carrossel.acionar(carrossel.indice); self.esperar(.3)
        self.assertEqual(self.app.folha.title(), 'Novo cartão')

        def descendentes(w):
            for filho in w.winfo_children():
                yield filho
                yield from descendentes(filho)
        entrada = next(w for w in descendentes(self.app.folha.body) if w.winfo_class() == 'TEntry')
        entrada.delete(0, 'end'); entrada.insert(0, 'Viagens')
        botao = [w for w in self.app.folha.footer.winfo_children()][-1]
        botao.invoke(); self.esperar(1.5)
        novo = self.banco.cartoes.listar()[-1]
        self.assertEqual(novo['nome'], 'Viagens')
        carrossel = self.app.carrossel_compras
        self.assertEqual(carrossel.grupos[carrossel.indice]['chave'], ('cartao', novo['id']))
        self.assertFalse(self.erros)


if __name__ == '__main__':
    unittest.main()
