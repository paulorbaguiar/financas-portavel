"""Assinaturas em cards, com consulta separada da edição."""
from material_ui import Frame, texto
from tkinter import StringVar
from material_ui import TEXT, MUTED, BLUE, SURFACE
from datetime import date
import sqlite3
from tkinter import ttk
from avisos import messagebox
from modelo import moeda, valor_editavel
from assinaturas import PERIODOS, proximas
from imagens import CampoImagem
from ui_basica import SeletorData
from material_ui import texto, Button, Panel, Galeria, capa, Letreiro, IconButton, BlocoCalendario, Combobox


class TelaAssinaturas:
    def __init__(self,app):
        self.app=app
        self.banco=app.assinaturas_banco
        self.rascunho=None
        self.mostrar()

    def mostrar(self):
        a=self.app
        if a.limpar_tela('assinaturas'): return
        a.cabecalho('Assinaturas',voltar=a.inicio,acao=('＋ Nova assinatura',self.editar),info=self.sobre_assinaturas)
        mensal,anual=self.banco.totais()
        registros=self.banco.listar()
        a.cards(a.page,[('Total mensal',moeda(mensal),'Somente planos mensais ativos'),('Custo anual previsto',moeda(anual),'Todos os planos ativos'),('Serviços ativos',str(sum(r['ativa'] for r in registros)),f'{sum(not r["ativa"] for r in registros)} cancelados')])
        texto(a.page,'Seus serviços',size=22,bold=True).pack(anchor='w',padx=10,pady=(20,12))
        self.galeria=Galeria(a.page);self.galeria.pack(fill='x')
        for r in registros:
            panel=Panel(self.galeria,padding=24,color=BLUE if r['ativa'] else SURFACE)
            titulo_cor,valor_cor=TEXT,MUTED
            footer=Frame(panel.body);footer.pack(side='bottom',fill='x',pady=(14,0))
            capa(panel.body,r['imagem'],icone=True)
            texto(panel.body,'ATIVA' if r['ativa'] else 'CANCELADA',size=9,muted=True).pack(anchor='center')
            Letreiro(panel.body,r['nome'],size=18,color=titulo_cor).pack(fill='x',pady=(8,12))
            texto(panel.body,moeda(r['valor']),size=25,bold=True,foreground=TEXT).pack(anchor='center')
            texto(panel.body,r['tipo']+' · por cobrança',muted=True).pack(anchor='center',pady=(2,14))
            datas=proximas(r,quantidade=1)
            texto(panel.body,'Próxima: '+(datas[0].strftime('%d/%m/%Y') if datas else '—'),muted=True).pack(anchor='center')
            IconButton(footer,'Ver assinatura',lambda i=r['id']:self.detalhes(i),'next').pack(anchor='center')
            self.galeria.adicionar(r['id'],panel)
        if not registros:
            box=a.painel('Nenhuma assinatura cadastrada')
            texto(box,'Use o botão + para adicionar seu primeiro serviço.',muted=True).pack(anchor='center')

    def sobre_assinaturas(self):
        mensal,anual=self.banco.totais()
        registros=self.banco.listar()
        self.app.informacoes('Sobre suas assinaturas',[
            ('Total mensal',moeda(mensal)),('Custo anual previsto',moeda(anual)),
            ('Serviços ativos',sum(r['ativa'] for r in registros)),
            ('Serviços cancelados',sum(not r['ativa'] for r in registros))],
            'O mensal inclui somente planos mensais ativos. O anual considera 12 mensalidades, 4 trimestres, 2 semestres ou 1 anuidade, pelos valores atuais. É uma previsão, sem histórico de pagamentos.')

    def detalhes(self,identificador):
        a=self.app
        self.identificador=identificador
        r=self.banco.obter(identificador)
        if a.limpar_tela(('assinatura',identificador)): return
        a.cabecalho(r['nome'],'Cancelada' if not r['ativa'] else '',self.mostrar,('Editar assinatura',lambda:self.editar(identificador)),info=lambda:self.sobre_servico(identificador))
        if r['imagem']: capa(a.page,r['imagem'],icone=True)
        a.cards(a.page,[('Valor por cobrança',moeda(r['valor']),''),('Periodicidade',r['tipo'],''),('Dia de cobrança',str(r['dia']),'')])
        box=a.painel('Próximas cobranças')
        datas=proximas(r)
        if datas:
            grade=Frame(box);grade.pack(fill='x')
            for i,d in enumerate(datas):
                grade.columnconfigure(i%3,weight=1,uniform='datas')
                BlocoCalendario(grade,d.strftime('%d/%m/%Y')).grid(row=i//3,column=i%3,sticky='ew',padx=3,pady=3)
        else: texto(box,'Nenhuma cobrança prevista.',muted=True).pack(anchor='center')
        Button(a.page,'Cancelar assinatura' if r['ativa'] else 'Reativar assinatura',self.alterar_situacao).pack(anchor='center',pady=(18,12))

    def sobre_servico(self,identificador):
        r=self.banco.obter(identificador)
        self.app.informacoes('Sobre o serviço',[
            ('Situação','Ativa' if r['ativa'] else 'Cancelada'),
            ('Primeira cobrança',date.fromisoformat(r['inicio']).strftime('%m/%Y')),
            ('Prioridade',r['prioridade'] or 'Não definida'),('Descrição',r['descricao'] or 'Sem descrição')],
            'Meses sem o dia escolhido usam o último dia do mês. Cancelar ou reativar altera somente este controle local; o contrato deve ser gerenciado diretamente com o serviço.',r['nome'])

    def editar(self,identificador=None):
        a=self.app
        self.identificador=identificador
        r=self.banco.obter(identificador) if identificador is not None else None
        def guardar():
            if identificador is None:
                self.rascunho={k:e.get() for k,e in self.campos.items()}
                self.rascunho['tipo']=self.tipo.get()
        body=a.criar_popup('Editar assinatura' if r else 'Nova assinatura',guardar)
        for botao in a.popup.footer.winfo_children(): botao.destroy()
        valores=dict(nome=r['nome'],valor=valor_editavel(r['valor']),dia=str(r['dia']),inicio=date.fromisoformat(r['inicio']).strftime('%m/%Y'),descricao=r['descricao'],prioridade=r['prioridade'],imagem=r['imagem'],tipo=r['tipo'],accent=r['accent']) if r else self.rascunho or dict(nome='',valor='',dia='',inicio=date.today().strftime('%m/%Y'),descricao='',prioridade='',imagem=None,tipo='Mensal',accent='Branco')
        form=Frame(body);form.pack(fill='x')
        form.columnconfigure(0,minsize=210)
        form.columnconfigure(1,weight=1)
        self.campos={}
        specs=[('nome','Nome do serviço'),('valor','Valor por cobrança (R$)'),('tipo','Periodicidade'),('dia','Dia de pagamento'),('inicio','Primeira cobrança'),('descricao','Descrição (opcional)'),('prioridade','Prioridade (opcional)')]
        for i,(key,title) in enumerate(specs):
            texto(form,title,size=12,bold=True).grid(row=i,column=0,sticky='nw',padx=(0,20),pady=(17,6))
            area=Frame(form);area.grid(row=i,column=1,sticky='ew',pady=6)
            if key=='inicio':
                campo=SeletorData(area,valores[key],somente_mes=True,estilo='Pill.TCombobox')
                campo.pack(fill='x')
            elif key in ('dia','prioridade','tipo'):
                opcoes=[str(d) for d in range(1,32)] if key=='dia' else ['Alta','Média','Baixa'] if key=='prioridade' else list(PERIODOS)
                if key=='prioridade':
                    IconButton(area,'Limpar prioridade',lambda:self.campos['prioridade'].set(''),'close').pack(side='right',padx=(6,0))
                campo=Combobox(area,values=opcoes,state='readonly',justify='center',style='Pill.TCombobox',width=8 if key=='dia' else 22)
                campo.set(valores[key] if valores[key] in opcoes else '')
                if key=='dia': campo.pack(anchor='w')
                else: campo.pack(side='left',fill='x',expand=True)
            else:
                campo=ttk.Entry(area,justify='center',style='Pill.TEntry')
                campo.insert(0,valores[key]);campo.pack(fill='x')
            if key=='tipo': self.tipo=campo
            else: self.campos[key]=campo
        if valores['prioridade'] and valores['prioridade'] not in ('Alta','Média','Baixa'):
            texto(body,'Prioridade anterior: '+valores['prioridade']+'. Selecione Alta, Média ou Baixa.',muted=True,wraplength=680,justify='center').pack(anchor='center')
        a.ajuda_formulario('O valor corresponde a uma cobrança do período escolhido. A prioridade é opcional.\nImagens: PNG, JPG, WebP, ICO, BMP ou GIF, até 20 MB.\nMeses sem o dia escolhido usam o último dia do mês.')
        # Mantém a escolha anterior no banco; a identidade por cores vem depois.
        self.campos['accent']=StringVar(body,value=valores.get('accent','Branco'))
        texto(form,'Ícone (opcional)',size=12,bold=True).grid(row=7,column=0,sticky='w',padx=(0,20),pady=6)
        self.campos['imagem']=CampoImagem(form,valores['imagem'],titulo='',icone=True,compacto=True)
        self.campos['imagem'].grid(row=7,column=1,sticky='w',pady=6)
        IconButton(a.popup.footer,'Salvar assinatura',self.salvar,'check',width=160,pill=True).pack(anchor='center')
        self.campos['nome'].focus_set()

    def salvar(self):
        campos={k:e.get() for k,e in self.campos.items()}
        campos['tipo']=self.tipo.get()
        try: identificador=self.banco.salvar(campos,self.identificador)
        except (ValueError,sqlite3.Error) as erro:
            self.app.erro('Confira a assinatura',erro);return
        nova=self.identificador is None
        self.rascunho=None
        self.app.fechar_popup()
        self.mostrar() if nova else self.detalhes(identificador)

    def alterar_situacao(self):
        r=self.banco.obter(self.identificador)
        ativa=not r['ativa']
        acao='Reativar' if ativa else 'Cancelar'
        if not messagebox.askyesno(acao+' assinatura',f'{acao} {r["nome"]} no controle local?\nO contrato deve ser gerenciado diretamente com o serviço.',parent=self.app.janela):return
        try:self.banco.definir_ativa(self.identificador,ativa)
        except (ValueError,sqlite3.Error) as erro:
            self.app.erro('Assinatura',erro);return
        self.detalhes(self.identificador)
