"""Regressões de layout e edição durante a troca de linguagem visual."""
import tempfile
import unittest
from pathlib import Path
from app import Aplicativo, tk
from modelo import Banco
from material_ui import Button, Letreiro, tintas
from acentos import viva
from movimento import esperar_movimento


def descendentes(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendentes(child)


class MaterialTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.banco=Banco(Path(self.tmp.name)/'teste.db')
        self.root=tk.Tk()
        self.app=Aplicativo(self.root,self.banco)

    def tearDown(self):
        self.root.update_idletasks()
        self.app.fechar()
        self.tmp.cleanup()

    def test_datas_visiveis_e_rodape_em_janela_menor(self):
        # O usuário abre o formulário a partir da janela principal já visível.
        self.root.update()
        self.app.nova_compra()
        self.root.update()
        self.assertGreaterEqual(self.app.popup.winfo_rootx(),self.root.winfo_rootx())
        self.assertLessEqual(self.app.popup.winfo_rootx()+self.app.popup.winfo_width(),
                            self.root.winfo_rootx()+self.root.winfo_width())
        self.app.popup.geometry('760x500')
        self.root.update()
        for chave in ('data_compra','primeiro_vencimento'):
            seletor=self.app.campos[chave]
            for widget in (seletor.dia,seletor.mes,seletor.ano):
                self.assertTrue(widget.winfo_viewable())
                self.assertEqual(widget.master.master,seletor)
                self.assertGreater(widget.winfo_height(),30)
                self.assertLessEqual(widget.winfo_rootx()+widget.winfo_width(),
                                     seletor.winfo_rootx()+seletor.winfo_width())
        footer=self.app.popup.footer
        self.assertLessEqual(footer.winfo_rooty()+footer.winfo_height(),
                            self.app.popup.winfo_rooty()+self.app.popup.winfo_height())
        botao=next(w for w in descendentes(footer) if isinstance(w,Button) and 'Cadastrar' in w.text)
        self.assertTrue(botao.winfo_viewable())

    def test_edicoes_preservam_acentos_e_dados_com_visual_neutro(self):
        i=self.banco.salvar(dict(descricao='Produto azul',data_compra='01/01/2026',
            valor_base='120',valor_total='120',quantidade='3',primeiro_vencimento='10/01/2026',accent='Azul'))
        self.app.home();self.root.update()
        esperar_movimento(self.root)
        card=self.app.lista.itens[i]
        self.assertEqual(card.grid_slaves(row=0,column=2)[0].cget('text'),'Produto azul')
        self.assertEqual(card.grid_slaves(row=0,column=2)[0].cget('fg'),tintas(viva('Azul')).texto)
        self.app.formulario_compra(i);self.root.update()
        self.app.campos['descricao'].delete(0,'end')
        self.app.campos['descricao'].insert(0,'Produto editado')
        self.app.salvar()
        self.assertEqual(self.banco.listar()[0]['accent'],'Azul')
        self.assertEqual(self.banco.listar()[0]['descricao'],'Produto editado')
        s=self.app.assinaturas_banco
        j=s.salvar(dict(nome='Serviço',valor='20',tipo='Semestral',dia='31',inicio='01/2026',accent='Coral',prioridade='Alta'))
        self.app.abrir_assinaturas()
        tela=self.app.tela_assinaturas
        tela.editar(j);self.root.update()
        self.app.popup.geometry('760x500');self.root.update()
        self.assertEqual(tuple(tela.campos['prioridade'].cget('values')),('Alta','Média','Baixa'))
        self.assertEqual(str(tela.campos['dia'].cget('state')),'readonly')
        tela.campos['valor'].delete(0,'end');tela.campos['valor'].insert(0,'25')
        tela.salvar()
        row=s.obter(j)
        self.assertEqual((row['accent'],row['tipo'],row['dia'],row['prioridade'],row['valor']),
                         ('Coral','Semestral',31,'Alta',2500))


if __name__=='__main__':
    unittest.main()
