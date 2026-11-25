import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch
from PIL import Image
from app import Aplicativo, tk
from modelo import Banco
from assinaturas import Assinaturas
from imagens import preparar_imagem, carregar_arquivo, CampoImagem


class ImagensTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name)/'teste.db'
        self.b = Banco(self.path)
        self.s = Assinaturas(self.b.conexao)
        self.compra = dict(descricao='Foto',data_compra='01/01/2026',valor_base='90',valor_total='120',quantidade='3',primeiro_vencimento='31/01/2026')
        self.assinatura = dict(nome='Ícone',valor='20',tipo='Mensal',dia='10',inicio='01/2026',prioridade='Alta')
        self.arquivo = Path(self.temp.name)/'foto.png'
        Image.new('RGBA',(240,120),(20,50,180,128)).save(self.arquivo)
        self.dados = carregar_arquivo(self.arquivo)

    def tearDown(self):
        self.b.fechar()
        self.temp.cleanup()

    def test_compra_assinatura_persistencia_independente_do_original(self):
        i = self.b.salvar({**self.compra,'imagem':self.dados})
        j = self.s.salvar({**self.assinatura,'imagem':self.dados})
        self.arquivo.unlink()
        self.b.fechar()
        self.b = Banco(self.path)
        self.s = Assinaturas(self.b.conexao)
        self.assertEqual(self.b.listar()[0]['imagem'],self.dados)
        self.assertEqual(self.s.obter(j)['imagem'],self.dados)
        self.b.salvar({**self.compra,'descricao':'Editada'},i)
        self.s.salvar({**self.assinatura,'valor':'30'},j)
        self.assertEqual(self.b.listar()[0]['imagem'],self.dados)
        self.assertEqual(self.s.obter(j)['imagem'],self.dados)
        self.b.definir_imagem(i,None)
        self.s.salvar({**self.assinatura,'imagem':None},j)
        self.assertIsNone(self.b.listar()[0]['imagem'])
        self.assertIsNone(self.s.obter(j)['imagem'])

    def test_invalida_nao_altera_cadastro(self):
        i = self.b.salvar({**self.compra,'imagem':self.dados})
        j = self.s.salvar({**self.assinatura,'imagem':self.dados})
        with self.assertRaises(ValueError): self.b.definir_imagem(i,b'invalida')
        with self.assertRaises(ValueError): self.s.salvar({**self.assinatura,'imagem':b'invalida'},j)
        with self.assertRaises(ValueError): self.b.salvar({**self.compra,'imagem':b'invalida'})
        self.assertEqual(len(self.b.listar()),1)
        self.assertEqual(self.b.listar()[0]['imagem'],self.dados)
        self.assertEqual(self.s.obter(j)['imagem'],self.dados)

    def test_redimensionamento_formatos_e_transparencia(self):
        for formato in ('JPEG','WEBP','BMP','GIF','ICO'):
            with self.subTest(formato=formato):
                entrada = BytesIO()
                Image.new('RGB',(64,64),'red').save(entrada,format=formato)
                saida = preparar_imagem(entrada.getvalue())
                with Image.open(BytesIO(saida)) as imagem:
                    self.assertEqual(imagem.format,'PNG')
        entrada = BytesIO()
        Image.new('RGBA',(2000,1000),(0,0,0,100)).save(entrada,format='PNG')
        with Image.open(BytesIO(preparar_imagem(entrada.getvalue()))) as imagem:
            self.assertEqual(imagem.size,(1600,800))
            self.assertEqual(imagem.getpixel((10,10))[3],100)

    def test_interface_selecao_rascunho_miniaturas_e_remocao(self):
        root = tk.Tk()
        root.withdraw()
        try:
            app = Aplicativo(root,self.b)
            app.home()
            app.nova_compra()
            self.assertNotIn('imagem',app.campos)
            app.popup.cancelar()
            i=self.b.salvar(self.compra)
            app.home()
            self.assertIn(i,app.galeria.cards)
            app.compra(i)
            self.assertFalse(hasattr(app,'imagem_compra'))
            app.abrir_assinaturas()
            tela = app.tela_assinaturas
            tela.editar()
            for chave,valor in self.assinatura.items():
                if chave == 'tipo': tela.tipo.set(valor)
                elif chave in ('dia','prioridade'): tela.campos[chave].set(valor)
                else:
                    tela.campos[chave].delete(0,'end'); tela.campos[chave].insert(0,valor)
            with patch('imagens.filedialog.askopenfilename',return_value=str(self.arquivo)):
                tela.campos['imagem'].escolher()
            tela.salvar()
            j = self.s.listar()[0]['id']
            self.assertIn(j,tela.galeria.cards)
            tela.editar(j)
            self.assertIsNotNone(tela.campos['imagem'].foto)
            with patch('imagens.filedialog.askopenfilename',return_value=''):
                tela.campos['imagem'].escolher()
            self.assertEqual(tela.campos['imagem'].get(),self.dados)
            tela.campos['imagem'].remover(); tela.salvar()
            self.assertIsNone(self.s.obter(j)['imagem'])
        finally:
            root.update_idletasks()
            root.destroy()

if __name__ == '__main__': unittest.main()
