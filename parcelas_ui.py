from datetime import date
import fonte
import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox
from modelo import moeda, valor_editavel, situacao


class TelaParcelas:
    def __init__(self, pai, banco, compra):
        self.banco, self.compra = banco, compra
        self.janela = tk.Toplevel(pai)
        self.janela.title('Parcelas — ' + compra['descricao'])
        self.janela.geometry('1000x610')
        self.janela.minsize(900, 580)
        self.janela.transient(pai)
        self.janela.grab_set()
        corpo = ttk.Frame(self.janela, padding=18)
        corpo.pack(fill='both', expand=True)
        ttk.Label(corpo, text=compra['descricao'], font=(fonte.FAMILIA, 15, 'bold')).pack(anchor='w')
        self.resumo = ttk.Label(corpo)
        self.resumo.pack(anchor='w', pady=10)
        area = ttk.Frame(corpo)
        area.pack(fill='both', expand=True)
        colunas = ('numero', 'vencimento', 'valor', 'situacao', 'pagamento', 'pago', 'desconto')
        self.lista = ttk.Treeview(area, columns=colunas, show='headings', selectmode='browse')
        for chave, rotulo in zip(colunas, ('Parcela', 'Vencimento', 'Valor previsto', 'Situação', 'Data do pagamento', 'Valor pago', 'Desconto')):
            self.lista.heading(chave, text=rotulo)
            self.lista.column(chave, width=125, minwidth=70, anchor='center')
        barra = ttk.Scrollbar(area, command=self.lista.yview)
        self.lista.configure(yscrollcommand=barra.set)
        self.lista.pack(side='left', fill='both', expand=True)
        barra.pack(side='right', fill='y')
        self.lista.bind('<<TreeviewSelect>>', self.selecionar)
        self.selecao = ttk.Label(corpo, text='Selecione uma parcela.')
        self.selecao.pack(anchor='w', pady=(12, 4))
        campos = ttk.Frame(corpo)
        campos.pack(fill='x')
        self.data, self.valor, self.novo_vencimento = (ttk.Entry(campos, width=18) for _ in range(3))
        for coluna, (rotulo, campo) in enumerate((('Data do pagamento', self.data), ('Valor pago (R$)', self.valor), ('Vencimento', self.novo_vencimento))):
            ttk.Label(campos, text=rotulo).grid(row=0, column=coluna, sticky='w', padx=(0, 15))
            campo.grid(row=1, column=coluna, sticky='w', padx=(0, 15), pady=5)
        acoes = ttk.Frame(corpo)
        acoes.pack(fill='x', pady=8)
        ttk.Button(acoes, text='Registrar quitação', command=self.pagar).pack(side='left')
        ttk.Button(acoes, text='Salvar vencimento', command=self.vencimento).pack(side='left', padx=8)
        ttk.Button(acoes, text='Desfazer pagamento', command=self.desfazer).pack(side='left')
        ttk.Label(corpo, text='Datas: DD/MM/AAAA. Pagamento antes do vencimento = antecipação.\nValor menor quita a parcela com desconto; não registra pagamento parcial.').pack(anchor='w')
        self.atualizar()

    def atualizar(self, selecionado=None):
        self.registros = {str(p['id']): p for p in self.banco.parcelas(self.compra['id'])}
        for item in self.lista.get_children():
            self.lista.delete(item)
        pendentes = [p for p in self.registros.values() if not p['data_pagamento']]
        pagos = [p for p in self.registros.values() if p['data_pagamento']]
        self.resumo.configure(text=f'{len(pagos)}/{len(self.registros)} quitadas • Faltam {len(pendentes)} parcelas • Saldo: {moeda(sum(p["valor"] for p in pendentes))} • Pago: {moeda(sum(p["valor_pago"] for p in pagos))}')
        for chave, p in self.registros.items():
            self.lista.insert('', 'end', iid=chave, values=(f'{p["numero"]}/{self.compra["quantidade"]}', self.formatar(p['vencimento']), moeda(p['valor']), situacao(p), self.formatar(p['data_pagamento']), moeda(p['valor_pago']) if p['data_pagamento'] else '—', moeda(p['valor'] - p['valor_pago']) if p['data_pagamento'] else '—'))
        if selecionado in self.registros:
            self.lista.selection_set(selecionado)
            self.selecionar()

    @staticmethod
    def formatar(valor):
        return date.fromisoformat(valor).strftime('%d/%m/%Y') if valor else '—'

    def atual(self):
        selecao = self.lista.selection()
        if not selecao:
            raise ValueError('Selecione uma parcela na lista.')
        return self.registros[selecao[0]]

    def selecionar(self, evento=None):
        if not self.lista.selection():
            return
        p = self.atual()
        self.selecao.configure(text=f'Parcela {p["numero"]} • {situacao(p)}')
        for campo, valor in ((self.data, self.formatar(p['data_pagamento']) if p['data_pagamento'] else date.today().strftime('%d/%m/%Y')), (self.valor, valor_editavel(p['valor_pago'] if p['data_pagamento'] else p['valor'])), (self.novo_vencimento, self.formatar(p['vencimento']))):
            campo.delete(0, 'end')
            campo.insert(0, valor)

    def executar(self, acao):
        try:
            p = self.atual()
            acao(p)
            self.atualizar(str(p['id']))
        except (ValueError, sqlite3.Error) as erro:
            messagebox.showwarning('Confira a operação', str(erro), parent=self.janela)

    def pagar(self):
        def acao(p):
            from modelo import dinheiro
            texto = self.valor.get().strip()
            valor = 0 if texto in ('0', '0,0', '0,00') else dinheiro(texto)
            if valor < p['valor'] and not messagebox.askyesno('Quitar com desconto', f'Quitar esta parcela por {moeda(valor)}, com desconto de {moeda(p["valor"] - valor)}?', parent=self.janela):
                return
            self.banco.pagar(p['id'], self.data.get(), texto)
        self.executar(acao)

    def vencimento(self):
        self.executar(lambda p: self.banco.vencimento(p['id'], self.novo_vencimento.get()))

    def desfazer(self):
        def acao(p):
            if p['data_pagamento'] and messagebox.askyesno('Desfazer pagamento', 'Remover o registro de pagamento e deixar esta parcela pendente?', parent=self.janela):
                self.banco.desfazer(p['id'])
        self.executar(acao)
