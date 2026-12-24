import tempfile
import unittest
from pathlib import Path
from datetime import date
from unittest.mock import patch
from modelo import Banco
from assinaturas import Assinaturas, proximas
from app import Aplicativo, tk


class AssinaturasTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / 'teste.db'
        self.b = Banco(self.path)
        self.s = Assinaturas(self.b.conexao)
        self.campos = dict(nome='Spotify', valor='20', tipo='Mensal', dia='31', inicio='01/2024', descricao='Música', prioridade='Alta')

    def tearDown(self):
        self.b.fechar()
        self.temp.cleanup()

    def test_ciclos_e_fim_de_mes(self):
        for tipo, esperado in [('Mensal', date(2024,2,29)), ('Trimestral',date(2024,4,30)), ('Semestral',date(2024,7,31)), ('Anual',date(2025,1,31))]:
            with self.subTest(tipo=tipo):
                i = self.s.salvar({**self.campos, 'tipo':tipo})
                self.assertEqual(proximas(self.s.obter(i), date(2024,2,1),1), [esperado])
        i = self.s.salvar(self.campos)
        datas = proximas(self.s.obter(i), date(2024,2,29),2)
        self.assertEqual(datas,[date(2024,2,29),date(2024,3,31)])
        self.assertEqual(proximas(self.s.obter(i),date(2025,2,1),1),[date(2025,2,28)])
        i = self.s.salvar({**self.campos,'inicio':'12/2030'})
        self.assertEqual(proximas(self.s.obter(i),date(2026,1,1),1),[date(2030,12,31)])

    def test_totais_edicao_cancelamento_persistencia(self):
        ids = [self.s.salvar({**self.campos,'tipo':tipo}) for tipo in ('Mensal','Trimestral','Semestral','Anual')]
        self.assertEqual(self.s.totais(), (2000,38000))
        self.s.salvar({**self.campos,'nome':'Novo nome','valor':'30','tipo':'Anual','prioridade':'Baixa','descricao':'Outra'},ids[0])
        self.assertEqual(self.s.totais(),(0,17000))
        self.s.definir_ativa(ids[1],False)
        self.assertEqual(self.s.totais(),(0,9000))
        self.assertEqual(proximas(self.s.obter(ids[1])),[])
        self.b.fechar()
        self.b = Banco(self.path)
        self.s = Assinaturas(self.b.conexao)
        self.assertEqual(self.s.obter(ids[0])['prioridade'],'Baixa')
        self.assertEqual(self.s.obter(ids[1])['ativa'],0)
        self.assertEqual(len(self.s.listar()),4)
        self.s.definir_ativa(ids[1],True)
        self.assertEqual(self.s.totais(),(0,17000))

    def test_validacao(self):
        for chave,valor in [('nome',' '),('valor','0'),('valor','-10'),('dia','0'),('dia','32'),('dia','1.5'),('tipo','Semanal'),('inicio','13/2026'),('inicio','01/0000')]:
            with self.subTest(chave=chave,valor=valor), self.assertRaises(ValueError):
                self.s.salvar({**self.campos,chave:valor})
        self.assertEqual(self.s.listar(),[])
        self.s.salvar({**self.campos,'descricao':'','prioridade':''})

    def test_navegacao_cadastro_edicao_cancelamento(self):
        root = tk.Tk()
        root.withdraw()
        try:
            app = Aplicativo(root,self.b)
            self.assertEqual(app.rota,'inicio')
            self.assertIsNone(app.folha)
            app.abrir_assinaturas()
            tela = app.tela_assinaturas
            tela.editar()
            for chave,valor in self.campos.items():
                if chave != 'tipo':
                    if chave in ('dia','prioridade'):
                        tela.campos[chave].set(valor)
                    else:
                        tela.campos[chave].delete(0,'end')
                        tela.campos[chave].insert(0,valor)
            tela.salvar()
            self.assertEqual(len(tela.lista.itens),1)
            i = self.s.listar()[0]['id']
            tela.editar(i)
            tela.tipo.set('Anual')
            tela.campos['valor'].delete(0,'end')
            tela.campos['valor'].insert(0,'100')
            tela.salvar()
            self.assertEqual(self.s.totais(),(0,10000))
            tela.detalhes(i)
            tela.alterar_situacao()
            self.assertEqual(self.s.totais(),(0,0))
            app.aviso.botao.invoke()
            self.assertEqual(self.s.totais(),(0,10000))
            tela.alterar_situacao()
            self.assertEqual(self.s.totais(),(0,0))
            app.inicio()
            app.home()
            app.nova_compra()
            app.campos['descricao'].insert(0,'Rascunho')
            app.folha.cancelar()
            app.inicio()
            app.abrir_assinaturas()
            app.inicio()
            app.home()
            app.nova_compra()
            self.assertEqual(app.campos['descricao'].get(),'Rascunho')
            app.folha.cancelar()
            root.update_idletasks()
        finally:
            root.destroy()

if __name__ == '__main__':
    unittest.main()
