"""Assinaturas em lista, com consulta separada da edição."""
from material_ui import Frame
from acentos import CampoCor, viva
from identidade_ui import inicial
from editorial_ui import Abre, Lista, destaque, detalhes_em_lista
from datetime import date
import sqlite3
from tkinter import ttk
from avisos import messagebox
from modelo import moeda, valor_editavel
from assinaturas import PERIODOS, proximas
from imagens import CampoImagem
from ui_basica import SeletorData
from material_ui import texto, Button, IconButton, Combobox
from cartoes_ui import CampoCartao, nome_cartao


class TelaAssinaturas:
    def __init__(self,app,mostrar=True):
        self.app=app
        self.banco=app.assinaturas_banco
        self.rascunho=None
        if mostrar: self.mostrar()

    def mostrar(self):
        a=self.app
        if a.limpar_tela('assinaturas'): return
        area=None
        a.cabecalho('Assinaturas',acao=('＋ Nova assinatura',self.editar),info=self.sobre_assinaturas,
            modo=('assinaturas',lambda:self.conteudo(area),self.recarregar))
        mensal,anual=self.banco.totais()
        registros=self.banco.listar()
        # O equivalente mensal inclui as frações de planos trimestrais, semestrais e anuais.
        equivalente=(anual+6)//12
        ativos=sum(r['ativa'] for r in registros)
        destaque(a.page,'Custo mensal equivalente',moeda(equivalente),f'{ativos} serviços ativos · '+moeda(anual)+' por ano',
            composicao=[dict(nome=r['nome'],valor=self.por_mes(r),cor=viva(r['accent']),letra=inicial(r['nome']),
                detalhe=moeda(self.por_mes(r))+' por mês  ·  '+r['tipo'],abrir=lambda i=r['id']:self.detalhes(i))
                for r in registros if r['ativa']])
        area=Frame(a.page);area.pack(fill='x')
        self.conteudo(area)

    @staticmethod
    def por_mes(r):
        intervalo=PERIODOS[r['tipo']]
        return (r['valor']+intervalo//2)//intervalo

    def recarregar(self):
        if self.app.chave_tela=='assinaturas': self.mostrar()

    def conteudo(self,area):
        """Lista ou cartões no mesmo lugar da página."""
        a=self.app
        for filho in area.winfo_children(): filho.destroy()
        registros=self.banco.listar()
        self.lista=Lista(area, cartas=True)
        if a.modo('assinaturas')=='cartao':
            itens=[]
            for r in registros:
                datas=proximas(r,quantidade=1)
                itens.append((r['cartao_id'],dict(titulo=r['nome'],
                    subtitulo=r['tipo'] if r['ativa'] else 'Cancelada',
                    data='Próxima '+datas[0].strftime('%d/%m/%Y') if datas else 'Sem cobranças previstas',
                    valor=moeda(r['valor']),letra=inicial(r['nome']),
                    mensal=self.por_mes(r) if r['ativa'] else 0,
                    abrir=lambda i=r['id']:self.detalhes(i))))
            def resumir(lista):
                n=len(lista)
                return dict(resumo=f'{n} assinatura'+('s' if n!=1 else ''),valor=moeda(sum(i['mensal'] for i in lista)),valor_rotulo='por mês')
            a.carrossel(area,'assinaturas',a.grupos_por_cartao(itens,resumir),self.recarregar,'Nenhuma assinatura neste cartão')
            return
        # A próxima cobrança primeiro; canceladas, sem data, no fim.
        ordem={r['id']:next(iter(proximas(r,quantidade=1)),date.max) for r in registros}
        for r in sorted(registros,key=lambda r:ordem[r['id']]):
            datas=proximas(r,quantidade=1)
            dia=datas[0].strftime('%d/%m/%Y') if datas else '—'
            sub=r['tipo'] if r['ativa'] else 'Cancelada'
            self.lista.linha(r['id'],r['nome'],sub,dia,moeda(r['valor']),r['accent'],'',
                               lambda i=r['id']:self.detalhes(i),letra=inicial(r['nome']))
        if not registros:
            a.painel('Nenhuma assinatura cadastrada',area)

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
        if a.limpar_tela(('assinatura',identificador),viva(r['accent'])): return
        a.cabecalho('','',lambda:a.voltar_detalhe('assinatura',identificador,self.mostrar),('Editar assinatura',lambda:self.editar(identificador)),info=lambda:self.sobre_servico(identificador))
        Abre(a.page,r['nome'],'Valor por cobrança',moeda(r['valor']),('' if r['ativa'] else 'Cancelada · ')+f'Dia {r["dia"]}',
            letra=inicial(r['nome']),imagem=r['imagem'])
        datas=proximas(r)
        detalhes_em_lista(a.page,[('Periodicidade',r['tipo']),
            ('Próxima cobrança',datas[0].strftime('%d/%m/%Y') if datas else '—'),
            ('Equivalente mensal',moeda(self.por_mes(r))),
            ('Cartão',nome_cartao(a.banco.cartoes.listar(),r['cartao_id'])),
            ('Cor',r['accent'])])
        Button(a.page,'Cancelar assinatura' if r['ativa'] else 'Reativar assinatura',self.alterar_situacao).pack(anchor='center',pady=(18,12))
        if len(datas)>1:
            box=a.painel('Cobranças seguintes')
            detalhes_em_lista(box,[(d.strftime('%d/%m/%Y'),moeda(r['valor'])) for d in datas[1:]])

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
        valores=dict(nome=r['nome'],valor=valor_editavel(r['valor']),dia=str(r['dia']),inicio=date.fromisoformat(r['inicio']).strftime('%m/%Y'),descricao=r['descricao'],prioridade=r['prioridade'],imagem=r['imagem'],tipo=r['tipo'],accent=r['accent'],cartao=r['cartao_id']) if r else self.rascunho or dict(nome='',valor='',dia='',inicio=date.today().strftime('%m/%Y'),descricao='',prioridade='',imagem=None,tipo='Mensal',accent='',cartao='')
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
        texto(form,'Cor',size=12,bold=True).grid(row=8,column=0,sticky='w',pady=6)
        self.campos['accent']=CampoCor(form,valores.get('accent') or a.cor_nova())
        self.campos['accent'].grid(row=8,column=1,sticky='ew',pady=6)
        texto(form,'Ícone (opcional)',size=12,bold=True).grid(row=7,column=0,sticky='w',padx=(0,20),pady=6)
        self.campos['imagem']=CampoImagem(form,valores['imagem'],titulo='',icone=True,compacto=True)
        self.campos['imagem'].grid(row=7,column=1,sticky='w',pady=6)
        texto(form,'Cartão (opcional)',size=12,bold=True).grid(row=9,column=0,sticky='w',padx=(0,20),pady=6)
        self.campos['cartao']=CampoCartao(form,a.banco.cartoes.listar(),valores.get('cartao'))
        self.campos['cartao'].grid(row=9,column=1,sticky='ew',pady=6)
        Button(a.popup.footer,'Salvar assinatura',self.salvar,icon='check',primary=True).pack(anchor='center')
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
