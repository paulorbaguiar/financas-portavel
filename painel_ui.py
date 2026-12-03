import fonte
import tkinter as tk
from tkinter import ttk
from datetime import date
from modelo import moeda
from resumo import calcular


class Painel:
    def __init__(self, pai, banco):
        self.banco = banco
        self.janela = tk.Toplevel(pai)
        self.janela.title('Resumo financeiro')
        self.janela.geometry('1100x720')
        self.janela.minsize(940, 660)
        self.janela.transient(pai)
        self.janela.grab_set()
        corpo = ttk.Frame(self.janela, padding=16)
        corpo.pack(fill='both', expand=True)
        ttk.Label(corpo, text='Resumo financeiro', font=(fonte.FAMILIA, 18, 'bold')).pack(anchor='w')
        self.indicadores = ttk.Frame(corpo)
        self.indicadores.pack(fill='x', pady=10)
        self.alerta = ttk.Label(corpo)
        self.alerta.pack(anchor='w', pady=(0, 10))
        abas = ttk.Notebook(corpo)
        abas.pack(fill='both', expand=True)
        self.compras = self.tabela(abas, 'Compras • próximas de terminar primeiro',
            [('descricao', 'Compra', 250), ('situacao', 'Situação', 145), ('progresso', 'Quitadas', 70), ('faltam', 'Faltam', 60), ('saldo', 'Saldo', 100), ('proximo', 'Próximo venc.', 105), ('termino', 'Último venc.', 105)])
        self.meses = self.tabela(abas, 'Parcelas pendentes por mês',
            [('mes', 'Mês do vencimento', 180), ('quantidade', 'Parcelas pendentes', 180), ('valor', 'Valor a pagar', 180)])
        ttk.Label(corpo, text='Perto de terminar: de 1 a 3 parcelas pendentes. Antecipadas também contam como quitadas.\nJuros pagos são estimados: juros distribuídos entre parcelas; descontos reduzem primeiro os juros da parcela.\nTotal contratado = valor pago + saldo restante + descontos. Meses anteriores incluem pendências vencidas.', wraplength=900).pack(anchor='w', pady=10)
        ttk.Button(corpo, text='Atualizar resumo', command=self.atualizar).pack(anchor='w')
        self.atualizar()

    @staticmethod
    def tabela(abas, titulo, colunas):
        frame = ttk.Frame(abas)
        abas.add(frame, text=titulo)
        tabela = ttk.Treeview(frame, columns=[c[0] for c in colunas], show='headings')
        for chave, rotulo, largura in colunas:
            tabela.heading(chave, text=rotulo)
            tabela.column(chave, width=largura, minwidth=50)
        barra = ttk.Scrollbar(frame, orient='vertical', command=tabela.yview)
        horizontal = ttk.Scrollbar(frame, orient='horizontal', command=tabela.xview)
        tabela.configure(yscrollcommand=barra.set, xscrollcommand=horizontal.set)
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)
        tabela.grid(row=0, column=0, sticky='nsew')
        barra.grid(row=0, column=1, sticky='ns')
        horizontal.grid(row=1, column=0, sticky='ew')
        return tabela

    def atualizar(self):
        r = calcular(self.banco)
        for widget in self.indicadores.winfo_children():
            widget.destroy()
        valores = [('Total contratado', moeda(r['total'])), ('Saldo restante', moeda(r['saldo'])),
            ('Valor pago', moeda(r['pago'])), ('Juros pagos (estimativa)', moeda(r['juros_pagos'])),
            ('Valor sem juros', moeda(r['base'])), ('Juros previstos', moeda(r['juros_previstos'])),
            ('Descontos obtidos', moeda(r['descontos'])), ('Parcelas pendentes', str(r['pendentes']))]
        for indice, (rotulo, valor) in enumerate(valores):
            coluna = indice % 4
            self.indicadores.columnconfigure(coluna, weight=1)
            caixa = ttk.LabelFrame(self.indicadores, text=rotulo, padding=8)
            caixa.grid(row=indice // 4, column=coluna, sticky='ew', padx=4, pady=4)
            ttk.Label(caixa, text=valor, font=(fonte.FAMILIA, 14, 'bold')).pack(anchor='w')
        self.alerta.configure(text=f'Quitadas: {r["quitadas"]} (antecipadas: {r["antecipadas"]}) • Vencidas: {r["vencidas"]} — {moeda(r["valor_vencido"])}\nVencem de hoje até daqui a 30 dias: {r["proximas"]} — {moeda(r["valor_proximo"])}')
        for tabela in (self.compras, self.meses):
            for item in tabela.get_children():
                tabela.delete(item)
        def data(valor):
            return date.fromisoformat(valor).strftime('%d/%m/%Y') if valor else '—'
        for c in r['compras']:
            self.compras.insert('', 'end', values=(c['descricao'], c['situacao'], f'{c["quitadas"]}/{c["quantidade"]}', c['faltam'], moeda(c['saldo']), data(c['proximo']), data(c['termino'])))
        for mes, grupo in sorted(r['meses'].items()):
            self.meses.insert('', 'end', values=(mes[5:] + '/' + mes[:4], grupo['quantidade'], moeda(grupo['valor'])))
        if not r['compras']:
            self.compras.insert('', 'end', values=('Nenhuma compra cadastrada.',))
        if not r['meses']:
            self.meses.insert('', 'end', values=('Nenhuma parcela pendente.',))
