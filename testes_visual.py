import tempfile,unittest
from pathlib import Path
from datetime import date
from unittest.mock import patch
from modelo import Banco
from resumo import mensal,calcular
from app import Aplicativo,tk

class VisualTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory()
  self.b=Banco(Path(self.temp.name)/'teste.db')
  self.c=self.b.salvar(dict(descricao='Teste',data_compra='01/01/2026',valor_base='90',valor_total='120',quantidade='3',primeiro_vencimento='10/01/2026'))
 def tearDown(self):
  self.b.fechar(); self.temp.cleanup()
 def test_mes_com_antecipacao_desconto_e_atrasos(self):
  p=self.b.parcelas(self.c)
  self.b.pagar(p[1]['id'],'05/01/2026','35')
  r=mensal(self.b,2026,2,date(2026,2,15))
  self.assertEqual((r['total'],r['pago'],r['saldo'],r['descontos']),(4000,3500,0,500))
  self.assertEqual(r['atrasados_anteriores'],4000)
  self.assertEqual(mensal(self.b,2026,1)['pago'],0)
  self.b.desfazer(p[1]['id'])
  self.assertEqual(mensal(self.b,2026,2)['saldo'],4000)
  self.b.vencimento(p[1]['id'],'10/03/2026')
  self.assertEqual(mensal(self.b,2026,2)['total'],0)
  self.assertEqual(mensal(self.b,2026,3)['total'],8000)
 def test_navegacao_e_atualizacao(self):
  root=tk.Tk()
  try:
   app=Aplicativo(root,self.b); root.update()
   self.assertEqual(app.rota,'inicio')
   app.home(); root.update()
   app.nova_compra()
   app.campos['descricao'].insert(0,'Rascunho preservado')
   app.popup.cancelar()
   app.compra(self.c); root.update()
   self.assertEqual(app.rota,'compra')
   p=self.b.parcelas(self.c)[0]
   app.parcela(p['id']); root.update()
   app.formulario_pagamento()
   app.pagamento_data.delete(0,'end'); app.pagamento_data.insert(0,'05/01/2026')
   app.pagar(); root.update()
   self.assertEqual(self.b.parcela(p['id'])['valor_pago'],4000)
   with patch('app.messagebox.askyesno',return_value=True): app.desfazer()
   self.assertIsNone(self.b.parcela(p['id'])['data_pagamento'])
   app.home(); root.update()
   app.nova_compra()
   self.assertEqual(app.campos['descricao'].get(),'Rascunho preservado')
   app.popup.cancelar()
   self.assertEqual(app.geral['saldo'],12000)
   app.mes=date(2026,12,1); app.trocar_mes(1)
   self.assertEqual(app.mes,date(2027,1,1))
   app.trocar_mes(-1); self.assertEqual(app.mes,date(2026,12,1))
   root.geometry('940x680'); root.update()
   self.assertLessEqual(app.page.winfo_height(),app.canvas.winfo_height())
  finally: root.destroy()

if __name__=='__main__': unittest.main()
