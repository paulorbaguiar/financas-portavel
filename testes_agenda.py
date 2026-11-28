"""Navegação da agenda com compras e assinaturas criadas no banco em memória."""
from datetime import date
import unittest

from app import Aplicativo, tk
from modelo import Banco
from acentos import CORES


class AgendaTests(unittest.TestCase):
    def setUp(self):
        self.root = tk.Tk()
        self.banco = Banco(':memory:')
        self.app = Aplicativo(self.root, self.banco)
        hoje = date.today()
        dia = hoje.strftime('%d/%m/%Y')
        compra = self.banco.salvar(dict(descricao='Notebook', valor_base='50', valor_total='50',
            quantidade='1', primeiro_vencimento=dia, data_compra=dia, accent='Azul-tinta'))
        self.parcela = self.banco.parcelas(compra)[0]['id']
        self.servico = self.app.assinaturas_banco.salvar(dict(nome='Música', valor='10', tipo='Mensal',
            dia=hoje.day, inicio=hoje.strftime('%m/%Y'), accent='Ameixa'))
        self.app.inicio()
        self.root.update()

    def tearDown(self):
        self.app.fechar()

    def test_parcela_paga_sai_da_agenda_mas_previsao_continua(self):
        chave = ('parcela', self.parcela)
        self.app.pagina.agenda.itens[chave].abrir.invoke()
        self.root.update()
        self.assertEqual(self.app.chave_tela, chave)
        self.app.formulario_pagamento()
        self.app.pagar()
        self.root.update()
        self.app.voltar_detalhe(*chave, lambda: self.fail('Origem perdida'))
        self.root.update()
        self.assertEqual(set(self.app.pagina.agenda.itens), {('assinatura', self.servico)})

    def test_cor_editada_no_formulario_atualiza_item_da_agenda(self):
        chave = ('assinatura', self.servico)
        self.app.pagina.agenda.itens[chave].abrir.invoke()
        self.root.update()
        tela = self.app.tela_assinaturas
        tela.editar(self.servico)
        tela.campos['accent'].set('Petróleo')
        tela.salvar()
        self.root.update()
        self.app.voltar_detalhe(*chave, lambda: self.fail('Origem perdida'))
        self.root.update()
        linha = self.app.pagina.agenda.itens[chave]
        marca = linha.grid_slaves(row=0, column=1)[0]
        self.assertEqual(marca.cget('bg'), linha.cget('bg'))
        self.assertEqual(tela.banco.obter(self.servico)['accent'], 'Petróleo')
        self.assertEqual(self.banco.listar()[0]['accent'], 'Azul-tinta')

    def test_seletor_distingue_compra_pagamento_e_vencimento(self):
        from tkinter import ttk
        from resumo import panorama
        compra=self.banco.salvar(dict(descricao='Teste de período',valor_base='120',valor_total='120',
            quantidade='2',data_compra='05/12/2023',primeiro_vencimento='10/01/2024'))
        parcela=self.banco.parcelas(compra)[0]
        self.banco.pagar(parcela['id'],'20/12/2023','55')
        historico,_,pendente=panorama(self.banco,date(2024,2,1))
        self.assertIn(('2023-12',12000,5500),historico)
        self.assertIn(('2024-01',0,0),historico)
        self.assertEqual(pendente,6000)
        self.app.inicio()
        self.root.update()
        def campos(w):
            for filho in w.winfo_children():
                if isinstance(filho,ttk.Combobox):
                    yield filho
                yield from campos(filho)
        mes,ano=campos(self.app.page)
        mes.current(1);ano.set('2024');ano.event_generate('<<ComboboxSelected>>')
        self.root.update()
        self.assertEqual(self.app.periodo_inicio,date(2024,2,1))
        self.assertEqual(set(self.app.pagina.agenda.itens),{('parcela',self.banco.parcelas(compra)[1]['id'])})
