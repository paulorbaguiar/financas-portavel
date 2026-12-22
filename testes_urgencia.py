"""O que vence primeiro aparece primeiro, e pagar é igual (e reversível) em toda tela."""
import unittest
from datetime import date, timedelta
from acentos import CORES, sugerir, viva
from app import Aplicativo, tk
from editorial_ui import data_curta
from modelo import Banco
from resumo import calcular, vencido_antes


class UrgenciaTests(unittest.TestCase):
    def setUp(self):
        self.banco = Banco(':memory:')
        self.hoje = date.today()
        self.velha = self.compra('Zebra', -70, 10)
        self.recente = self.compra('Anel', -3, 2, 'Bordô')
        self.futura = self.compra('Abajur', 5, 1)
        self.root = tk.Tk()
        self.root.geometry('1200x860')
        self.erros = []
        self.root.report_callback_exception = lambda *erro: self.erros.append(erro)
        self.app = Aplicativo(self.root, self.banco)
        self.root.update()

    def compra(self, nome, dias, parcelas, cor='Azul'):
        dia = (self.hoje + timedelta(days=dias)).strftime('%d/%m/%Y')
        return self.banco.salvar(dict(descricao=nome, data_compra=(self.hoje - timedelta(days=90)).strftime('%d/%m/%Y'),
            valor_base='100', valor_total='100', quantidade=str(parcelas), primeiro_vencimento=dia, accent=cor))

    def tearDown(self):
        self.root.update_idletasks()
        self.app.fechar()
        self.assertFalse(self.erros)

    def test_vencidas_primeiro_com_selo_e_botao_forte(self):
        self.app.home(); self.root.update()
        self.assertEqual(list(self.app.lista.itens), [self.velha, self.recente, self.futura])
        linhas = self.app.lista.itens
        self.assertEqual(linhas[self.velha].selo.texto, 'Vencida há 70 dias')
        self.assertIsNone(linhas[self.futura].selo)
        botao = lambda i: linhas[i].grid_slaves(row=0, column=6)[0]
        self.assertTrue(botao(self.velha).primary)
        self.assertFalse(botao(self.futura).primary)

    def test_encerradas_ficam_no_fim(self):
        p = self.banco.parcelas(self.futura)[0]
        self.banco.pagar(p['id'], self.hoje.strftime('%d/%m/%Y'), '100')
        self.assertEqual(calcular(self.banco)['compras'][-1]['id'], self.futura)

    def test_vencido_antes_nao_repete_o_mes(self):
        mes = self.hoje.replace(day=1)
        esperado = sum(p['valor'] for i in (self.velha, self.recente, self.futura) for p in self.banco.parcelas(i)
                       if p['vencimento'] < mes.isoformat())
        self.assertGreater(esperado, 0)
        self.assertEqual(vencido_antes(self.banco, mes), esperado)

    def test_mesma_cor_na_lista_e_na_pagina(self):
        self.app.home(); self.root.update()
        cor = self.app.lista.itens[self.recente].cor_cartao
        self.app.compra(self.recente); self.root.update()
        self.assertEqual(self.app.pagina.cor, cor)
        self.assertEqual(cor, viva('Bordô'))

    def test_pagar_fica_na_tela_e_desfazer_volta_atras(self):
        for abrir, rota in ((self.app.home, 'home'), (lambda: self.app.compra(self.velha), ('compra', self.velha))):
            abrir(); self.root.update()
            primeira = self.banco.parcelas(self.velha)[0]['id']
            if rota == 'home': self.app.pagar_proxima(self.velha)
            else: self.app.proxima.pagar.invoke()
            self.assertEqual(self.app.chave_tela, rota)
            self.app.pagar(); self.root.update()
            self.assertEqual(self.app.chave_tela, rota)
            self.assertTrue(self.banco.parcela(primeira)['data_pagamento'])
            self.app.aviso.botao.invoke(); self.root.update()
            self.assertIsNone(self.banco.parcela(primeira)['data_pagamento'])
            self.assertEqual(self.app.chave_tela, rota)

    def test_aviso_some_ao_mudar_de_tela(self):
        self.app.home(); self.root.update()
        self.app.avisar('Teste')
        aviso = self.app.aviso
        self.app.inicio(); self.root.update()
        self.assertFalse(aviso.winfo_exists())

    def test_cor_sugerida_evita_repetir(self):
        usadas = []
        for _ in range(len(CORES) - 1):
            usadas.append(sugerir(usadas))
        self.assertEqual(len(set(usadas)), len(CORES) - 1)
        self.assertNotIn('Branco', usadas)

    def test_paleta_nivelada_em_dois_registros(self):
        from acentos import EDITORIAIS, PASTEIS, luminancia, tinta
        fundas = [luminancia(viva(n)) for n in EDITORIAIS]
        self.assertLess(max(fundas) - min(fundas), .01)
        self.assertTrue(all(tinta(viva(n)) == '#ffffff' for n in EDITORIAIS))
        self.assertTrue(all(tinta(viva(n)) == '#191916' for n in PASTEIS))

    def test_data_curta(self):
        hoje = date(2026, 12, 22)
        self.assertEqual(data_curta('24/12/2026', hoje), ('24 dez', 'em 2 dias'))
        self.assertEqual(data_curta('15/12/2026', hoje), ('15 dez', ''))
        self.assertEqual(data_curta('29/01/2027', hoje), ('29 jan', '2027'))
        self.assertEqual(data_curta('—', hoje), ('—', ''))


if __name__ == '__main__':
    unittest.main()
