"""Finanças locais: consultas em cards e formulários em janelas separadas."""
import os
import json
import sqlite3
import time
from contextlib import closing
from collections import OrderedDict
from pathlib import Path
from datetime import date

PASTA = Path(__file__).resolve().parent

import tkinter as tk
from tkinter import ttk
from material_ui import Frame, Icone, TEXT, MUTED, SURFACE, ACCENTS, PINK, YELLOW, GREEN, NAV, NAV_TEXT
from avisos import messagebox
from modelo import Banco, moeda, valor_editavel, situacao, dinheiro, ler_data
from resumo import calcular, mensal
from assinaturas import Assinaturas
from assinaturas_ui import TelaAssinaturas
from ui_basica import field, table, date_field, choice_field, SeletorData
from tabela_parcelas import TabelaParcelas
from icones_compras import CampoIcone, ilustracao, nome_icone
from acentos import CampoCor
from cartas_ui import CartaCompra
from material_ui import BG, aplicar, texto, Panel, Button, Galeria, Popup, Scrollbar, RolagemCanvas, IconButton

MESES = ('Janeiro','Fevereiro','Março','Abril','Maio','Junho','Julho','Agosto','Setembro','Outubro','Novembro','Dezembro')


class PaginaRolavel(tk.Frame):
    """Cada página mantém a própria área de rolagem e a barra correspondente."""
    def __init__(self, parent, rota, versao):
        super().__init__(parent, bg=BG)
        self.rota = rota
        self.versao = versao
        self.estado = {}
        self.canvas = tk.Canvas(self, bg=BG, highlightthickness=0)
        self.rolagem = RolagemCanvas(self.canvas)
        self.barra = Scrollbar(self, command=self.rolagem.comando, roda=self.rolagem.roda)
        self.canvas.configure(yscrollcommand=self.barra.set)
        self.barra.pack(side='right', fill='y')
        self.canvas.pack(fill='both', expand=True)
        self.page = Frame(self.canvas, padding=(24,20))
        self.item = self.canvas.create_window(0, 0, window=self.page, anchor='nw')
        self.largura = 0
        self.regiao = None
        self.canvas.bind('<Configure>', self.redimensionar)
        self.page.bind('<Configure>', self.atualizar_regiao)

    def redimensionar(self, evento):
        if evento.width != self.largura:
            self.largura = evento.width
            self.canvas.itemconfigure(self.item, width=evento.width)
        self.atualizar_regiao()

    def atualizar_regiao(self, evento=None):
        altura = max(self.page.winfo_reqheight(), self.canvas.winfo_height())
        tamanho = (self.largura, altura)
        if tamanho != self.regiao:
            self.regiao = tamanho
            self.canvas.configure(scrollregion=(0, 0, *tamanho))


class TransicaoPagina(tk.Frame):
    """Cortina de entrada nas telas novas e um traço discreto nos retornos."""
    def __init__(self,parent):
        super().__init__(parent,bg=BG,takefocus=False)
        self.legenda=tk.Label(self,bg=BG,fg=MUTED,font=('Segoe UI',11))
        self.traco=tk.Frame(self,bg=PINK)
        self.job=None
        self.bind('<Destroy>',self.encerrar,add='+')

    def encerrar(self,event=None):
        if event is not None and event.widget is not self: return
        if self.job is not None:
            self.after_cancel(self.job)
            self.job=None
        if event is None:
            self.place_forget()

    def cobrir(self,rota,em_cache):
        self.encerrar()
        if em_cache:
            self.legenda.place_forget()
            self.traco.place(x=0,y=0,relx=0,rely=0,anchor='nw',width=0,height=0,relwidth=1,relheight=1)
            self.place(relx=1,y=0,anchor='ne',relwidth=1,height=3,relheight=0)
        else:
            nomes={'inicio':'Visão geral','home':'Compras','assinaturas':'Assinaturas',
                   'compra':'Compra','parcela':'Parcela','assinatura':'Assinatura'}
            self.legenda.configure(text=nomes[rota])
            self.legenda.place(relx=.5,rely=.5,anchor='center')
            self.traco.place(relx=.5,rely=.5,y=19,anchor='center',width=32,height=3,relwidth=0,relheight=0)
            self.place(relx=1,y=0,anchor='ne',relwidth=1,relheight=1,height=0)
        self.lift()

    def revelar(self):
        self.lift()
        inicio=time.perf_counter()
        def quadro():
            self.job=None
            t=min(1,(time.perf_counter()-inicio)/0.15)
            if t>=1:
                self.place_forget()
            else:
                self.place_configure(relwidth=(1-t)**2)
                self.job=self.after(15,quadro)
        quadro()


class Aplicativo:
    def __init__(self, janela, banco):
        self.janela,self.banco=janela,banco
        self.assinaturas_banco=Assinaturas(banco.conexao)
        arquivo_banco=banco.conexao.execute('PRAGMA database_list').fetchone()[2]
        self.preferencias_path=Path(arquivo_banco).with_name('preferencias-ui.json') if arquivo_banco else None
        self.preferencias={}
        if self.preferencias_path:
            try:
                dados=json.loads(self.preferencias_path.read_text(encoding='utf-8'))
                if isinstance(dados,dict):self.preferencias=dados
            except (OSError,ValueError):pass
        self.mostrar_quitadas=self.preferencias.get('mostrar_quitadas') is True
        self.mes=date.today().replace(day=1)
        self.rascunho=self.padrao()
        self.rota=None
        self.popup=None
        self.transicao_job=None
        self.posicoes={}
        self.chave_tela=None
        self.preparando=False
        self.cache_telas=OrderedDict()
        self.tela_visivel=None
        aplicar(janela)
        janela.title('Finanças pessoais')
        if os.name == 'nt' and (PASTA/'financas-pessoais.ico').exists():
            janela.iconbitmap(default=str(PASTA/'financas-pessoais.ico'))
        janela.geometry('1200x860');janela.minsize(940,680)
        janela.protocol('WM_DELETE_WINDOW',self.fechar)
        janela.bind('<Destroy>',self.cancelar_transicao,add='+')
        self.criar_navegacao()
        self.area_paginas=tk.Frame(janela,bg=BG)
        self.area_paginas.pack(fill='both',expand=True)
        self.cortina=TransicaoPagina(self.area_paginas)
        self.pagina=None
        janela.bind('<MouseWheel>',self.rolar)
        self.inicio()

    def criar_navegacao(self):
        self.sidebar_panel=Panel(self.janela,color=NAV,padding=16,width=202)
        self.sidebar_panel.pack(side='left',fill='y',padx=(6,0),pady=6)
        self.sidebar=self.sidebar_panel.body
        texto(self.sidebar,'finanças.',size=23,bold=True,foreground=NAV_TEXT).pack(anchor='w',pady=(8,38))
        texto(self.sidebar,'SEU ESPAÇO',size=9,foreground='#bcb9ae').pack(anchor='w',pady=(0,16))
        self.nav_buttons={}
        self.secao_selecionada=None
        for key,title,command in [('inicio','Visão geral',self.inicio),('home','Compras',self.home),('assinaturas','Assinaturas',self.abrir_assinaturas)]:
            button=Button(self.sidebar,title,command,width=154,
                icon='wallet' if key=='home' else 'repeat' if key=='assinaturas' else 'calendar',
                fill=NAV,ink=NAV_TEXT,hover_color='#33332d',pill=True)
            button.pack(fill='x',pady=4)
            self.nav_buttons[key]=button
        texto(self.sidebar,'Finanças pessoais\nTudo no seu computador.',size=9,
            foreground='#bcb9ae',justify='left').pack(side='bottom',anchor='w',pady=12)

    def atualizar_navegacao(self,rota):
        secao=rota[0] if isinstance(rota,tuple) else rota
        secao='assinaturas' if secao=='assinatura' else 'home' if secao in ('compra','parcela') else secao
        if secao==self.secao_selecionada: return
        for key in (self.secao_selecionada,secao):
            if key is None: continue
            button=self.nav_buttons[key]
            button.cores(PINK if key==secao else NAV,TEXT if key==secao else NAV_TEXT,
                '#e5a6ca' if key==secao else '#33332d')
        self.secao_selecionada=secao

    def rolar(self,event):
        if self.tela_visivel and event.widget.winfo_class() not in ('Treeview','TCombobox'):
            return self.tela_visivel.rolagem.roda(event)

    @staticmethod
    def padrao():
        return dict(descricao='',data_compra=date.today().strftime('%d/%m/%Y'),valor_base='',valor_total='',quantidade='1',primeiro_vencimento='',accent='Rosa',icone='')

    @staticmethod
    def data(valor):
        return date.fromisoformat(valor).strftime('%d/%m/%Y') if valor else '—'

    def versao_tela(self,rota):
        # total_changes cobre gravações locais; data_version detecta outra conexão.
        return (self.banco.conexao.total_changes,
            self.banco.conexao.execute('PRAGMA data_version').fetchone()[0],date.today(),
            self.mes if rota=='home' else None,
            self.mostrar_quitadas if rota=='home' else None)

    def estado_tela(self):
        nomes={'home':('geral','galeria','mensal_box','resumo_mes','mes_widgets'),
               'compra':('compra_id','lista_parcelas'),'parcela':('parcela_id','compra_id')}.get(self.rota,())
        estado={nome:getattr(self,nome) for nome in nomes if hasattr(self,nome)}
        if self.rota=='assinaturas' and hasattr(self,'tela_assinaturas'):
            estado['_galeria_assinaturas']=self.tela_assinaturas.galeria
        return estado

    def restaurar_estado(self,estado):
        for nome,valor in estado.items():
            if nome=='_galeria_assinaturas': self.tela_assinaturas.galeria=valor
            else: setattr(self,nome,valor)

    def cancelar_transicao(self,event=None):
        if event is not None and event.widget != self.janela: return
        if self.transicao_job:
            self.janela.after_cancel(self.transicao_job)
            self.transicao_job=None

    def limpar_tela(self,rota):
        versao=self.versao_tela(rota)
        if self.pagina and rota==self.chave_tela and versao==self.pagina.versao:
            return True
        self.cancelar_transicao()
        self.cortina.encerrar()
        anterior=self.tela_visivel
        if self.preparando:
            self.pagina.destroy()
        elif anterior:
            anterior.rolagem.cancelar()
            self.posicoes[anterior.rota]=anterior.canvas.yview()[0]
            anterior.estado=self.estado_tela()
            self.cache_telas[anterior.rota]=anterior

        pagina=self.cache_telas.pop(rota,None)
        reutilizada=pagina is not None and pagina.versao==versao
        secao=rota[0] if isinstance(rota,tuple) else rota
        animar=anterior is not None and rota!=anterior.rota
        if animar:
            self.atualizar_navegacao(rota)
            self.cortina.cobrir(secao,reutilizada)
            self.cortina.update_idletasks()
        if not reutilizada:
            if pagina and pagina is not anterior:
                pagina.destroy()
            pagina=PaginaRolavel(self.area_paginas,rota,versao)
        else:
            self.restaurar_estado(pagina.estado)
        self.pagina=pagina
        self.canvas,self.page,self.page_id=pagina.canvas,pagina.page,pagina.item
        self.chave_tela=rota
        self.rota=secao
        self.atualizar_navegacao(rota)
        self.preparando=pagina is not anterior
        if self.preparando:
            if anterior:
                pagina.lower(anterior)
            pagina.place(x=0,y=0,relwidth=1,relheight=1)
            self.transicao_job=self.janela.after_idle(self.exibir_tela)
        return reutilizada

    def exibir_tela(self):
        self.transicao_job=None
        pagina=self.pagina
        # A geometria e os desenhos pendentes terminam sob a página anterior.
        self.janela.update_idletasks()
        if pagina is not self.pagina or not pagina.winfo_exists():
            return
        pagina.atualizar_regiao()
        pagina.canvas.yview_moveto(self.posicoes.get(pagina.rota,0))
        self.janela.update_idletasks()
        anterior=self.tela_visivel
        if self.cortina.winfo_manager():
            pagina.lower(self.cortina)
            self.cortina.revelar()
        else:
            pagina.lift()
        self.tela_visivel=pagina
        self.preparando=False
        if anterior:
            if anterior in self.cache_telas.values():
                anterior.place_forget()
            else:
                anterior.destroy()
        while len(self.cache_telas)>5:
            _,antiga=self.cache_telas.popitem(last=False)
            antiga.destroy()

    def cabecalho(self,titulo,subtitulo='',voltar=None,acao=None,info=None,extra=None):
        topo=Frame(self.page);topo.pack(fill='x')
        if voltar: IconButton(topo,'Voltar',voltar,'back').pack(side='left')
        if info: IconButton(topo,'Informações',info,'info').pack(side='right')
        if acao: IconButton(topo,acao[0],acao[1],None).pack(side='right',padx=(0,8))
        if extra: IconButton(topo,extra[0],extra[1],extra[2]).pack(side='right',padx=(0,8))
        label=texto(self.page,titulo,size=30,bold=True,justify='left',anchor='w',wraplength=800)
        label.pack(fill='x',padx=20,pady=(14,10 if subtitulo else 28))
        def ajustar_titulo(event):
            if event.width!=int(str(label.cget('wraplength'))):
                label.configure(wraplength=max(1,event.width))
        label.bind('<Configure>',ajustar_titulo)
        if subtitulo:
            texto(self.page,subtitulo,muted=True,justify='left',anchor='w',wraplength=800).pack(fill='x',padx=20,pady=(0,24))

    def informacoes(self,titulo,dados=(),nota='',nome=''):
        body=self.criar_popup(titulo)
        if nome:
            texto(body,nome,size=18,bold=True,anchor='center',justify='center',wraplength=680).pack(fill='x',pady=(0,18))
        for rotulo,valor in dados:
            linha=Frame(body);linha.pack(fill='x',pady=7)
            linha.columnconfigure(0,weight=1,uniform='info')
            linha.columnconfigure(1,weight=1,uniform='info')
            texto(linha,rotulo,muted=True,wraplength=300).grid(row=0,column=0,sticky='w')
            texto(linha,str(valor),bold=True,wraplength=340,justify='right',anchor='e').grid(row=0,column=1,sticky='e')
        if nota:
            texto(body,nota,muted=True,wraplength=680,justify='center',anchor='center').pack(fill='x',pady=(20,0))
        return body

    def ajuda_formulario(self,mensagem):
        popup=self.popup
        IconButton(popup.cabecalho,'Ajuda',lambda:messagebox.showinfo('Informações',mensagem,parent=popup),'info').grid(row=0,column=2)

    def painel(self,title=None,parent=None):
        panel=Panel(parent or self.page)
        panel.pack(fill='x',pady=4)
        if title: texto(panel.body,title,size=22,bold=True).pack(anchor='center',pady=(0,16))
        return panel.body

    def cards(self,parent,entries,centralizado=True):
        row=Frame(parent);row.pack(fill='x',pady=6)
        panels=[]
        for i,(title,value,subtitle) in enumerate(entries):
            row.columnconfigure(i,weight=1,uniform='metrics')
            panel=Panel(row,padding=20,color=ACCENTS[i%len(ACCENTS)])
            panel.grid(row=0,column=i,sticky='nsew',padx=3)
            anchor='w'
            texto(panel.body,title,muted=True).pack(anchor=anchor,pady=(8,0) if centralizado else 0)
            texto(panel.body,value,size=28 if centralizado else 24,bold=True).pack(anchor=anchor,pady=(12,8))
            panels.append(panel)
        colunas=None
        def organizar(event):
            nonlocal colunas
            n=max(1,min(len(panels),event.width//260))
            if n==colunas: return
            colunas=n
            for i in range(len(panels)):
                row.columnconfigure(i,weight=1 if i<n else 0,uniform='metrics' if i<n else '')
            for i,panel in enumerate(panels):
                panel.grid(row=i//n,column=i%n,sticky='nsew',padx=3,pady=3)
        row.bind('<Configure>',organizar)

    def inicio(self):
        if self.limpar_tela('inicio'): return
        texto(self.page,'FINANÇAS PESSOAIS',size=10,muted=True).pack(anchor='w',padx=10,pady=(20,12))
        texto(self.page,'Seu dinheiro, com clareza.',size=30,bold=True).pack(anchor='center')
        texto(self.page,'Uma visão dos seus compromissos e serviços.',muted=True).pack(anchor='center',pady=(10,24))
        r=calcular(self.banco)
        mensal,anual=self.assinaturas_banco.totais()
        self.cards(self.page,[('Saldo das compras',moeda(r['saldo']),''),('Compras já pagas',moeda(r['pago']),''),('Assinaturas / mês',moeda(mensal),'')])
        row=Frame(self.page);row.pack(fill='x',pady=(18,0))
        for i,(titulo,sub,acao) in enumerate([('Compra Parcelada','Compras, parcelas e pagamentos.',self.home),('Assinaturas','Seus serviços e cobranças recorrentes.',self.abrir_assinaturas)]):
            row.columnconfigure(i,weight=1,uniform='inicio')
            panel=Panel(row,padding=24,color=YELLOW if i==0 else GREEN);panel.grid(row=0,column=i,sticky='nsew',padx=10)
            Icone(panel.body,'wallet' if i==0 else 'repeat',tamanho=40).pack(anchor='center')
            texto(panel.body,titulo,size=20,bold=True).pack(anchor='center',pady=(18,8))
            texto(panel.body,sub,muted=True,justify='center').pack(anchor='center')
            Button(panel.body,'Abrir '+titulo,acao,icon='next',primary=True).pack(anchor='center',pady=(20,0))

    def abrir_assinaturas(self):
        if hasattr(self,'tela_assinaturas'): self.tela_assinaturas.mostrar()
        else: self.tela_assinaturas=TelaAssinaturas(self)

    def home(self):
        if self.limpar_tela('home'): return
        self.cabecalho('Compras parceladas',voltar=self.inicio,acao=('＋ Nova compra',self.nova_compra),info=self.sobre_compras,
            extra=('Ocultar compras quitadas' if self.mostrar_quitadas else 'Mostrar compras quitadas',
                self.alternar_quitadas,'eye' if self.mostrar_quitadas else 'eye-closed'))
        r=self.geral=calcular(self.banco)
        self.cards(self.page,[('Falta pagar',moeda(r['saldo']),f'{r["pendentes"]} parcelas pendentes'),('Valor pago',moeda(r['pago']),f'{r["quitadas"]} quitadas · {r["antecipadas"]} antecipadas'),('Juros pagos',moeda(r['juros_pagos']),'Estimativa proporcional')])
        self.mensal_box=self.painel()
        self.atualizar_mes()
        texto(self.page,'Suas compras',size=22,bold=True).pack(anchor='w',padx=10,pady=(20,12))
        self.galeria=Galeria(self.page,card_size=(CartaCompra.LARGURA,CartaCompra.ALTURA));self.galeria.pack(fill='x')
        registros={c['id']:c for c in self.banco.listar()}
        for rcompra in r['compras']:
            c=registros[rcompra['id']]
            if not self.mostrar_quitadas and not c['cancelada'] and not rcompra['faltam']:continue
            card=CartaCompra(self.galeria,c,rcompra,self.banco.parcelas(c['id']),
                abrir=lambda i=c['id']:self.compra(i),pagar=lambda i=c['id']:self.pagar_proxima(i))
            self.galeria.adicionar(c['id'],card)
        if not registros:
            box=self.painel('Nenhuma compra cadastrada')
            texto(box,'Use o botão + para começar.',muted=True).pack(anchor='center')
        elif not self.galeria.cards:
            box=self.painel('Suas compras estão quitadas')
            texto(box,'Use o botão de olho para mostrar as compras quitadas.',muted=True).pack(anchor='center')

    def alternar_quitadas(self):
        self.mostrar_quitadas=not self.mostrar_quitadas
        self.preferencias['mostrar_quitadas']=self.mostrar_quitadas
        if self.preferencias_path:
            try:self.preferencias_path.write_text(json.dumps(self.preferencias,ensure_ascii=False,indent=2),encoding='utf-8')
            except OSError as erro:self.erro('Não foi possível salvar a preferência',erro)
        self.home()

    def sobre_compras(self):
        r=calcular(self.banco)
        self.informacoes('Sobre suas compras',[
            ('Total contratado',moeda(r['total'])),('Valor sem juros',moeda(r['base'])),
            ('Descontos obtidos',moeda(r['descontos'])),('Parcelas pendentes',r['pendentes']),
            ('Parcelas quitadas',r['quitadas']),('Antecipadas',r['antecipadas']),
            ('Pago em canceladas',moeda(r['pago_canceladas'])),('Reembolsos',moeda(r['reembolsos'])),
            ('Gasto líquido em canceladas',moeda(r['pago_canceladas']-r['reembolsos']))],
            'Os totais excluem compras canceladas. Juros pagos são estimados proporcionalmente; descontos reduzem primeiro os juros. Perto de terminar: até três parcelas pendentes.')

    def pagar_proxima(self,compra_id):
        try:
            pendentes=[p for p in self.banco.parcelas(compra_id) if not p['data_pagamento']]
            if not pendentes:
                self.home();return
            p=min(pendentes,key=lambda p:(p['vencimento'],p['numero']))
            hoje=date.today().strftime('%d/%m/%Y')
            if not messagebox.askyesno('Pagar próxima parcela',
                    f'Confirmar pagamento da parcela {p["numero"]}?\nValor: {moeda(p["valor"])}\nVencimento: {self.data(p["vencimento"])}\nData do pagamento: {hoje}',parent=self.janela): return
            caminho=self.banco.conexao.execute('PRAGMA database_list').fetchone()[2]
            if caminho:
                pasta=Path(caminho).parent/'backups';pasta.mkdir(exist_ok=True)
                with closing(sqlite3.connect(pasta/f'antes-pagamento-{time.time_ns()}.sqlite3')) as copia:
                    self.banco.conexao.backup(copia)
            self.banco.pagar(p['id'],hoje,valor_editavel(p['valor']))
        except (ValueError,sqlite3.Error,OSError) as erro:
            self.erro('Confira o pagamento',erro);return
        self.home()

    def atualizar_mes(self):
        r=self.resumo_mes=mensal(self.banco,self.mes.year,self.mes.month)
        if (getattr(self,'mes_widgets',None) and self.mes_widgets[0].winfo_exists()
                and self.mes_widgets[0].master.master == self.mensal_box):
            self.mes_widgets[0].configure(text=f'{MESES[self.mes.month-1]} {self.mes.year}')
            self.mes_widgets[1].configure(text=f'Previsto {moeda(r["total"])}     ·     Pago {moeda(r["pago"])}     ·     Falta {moeda(r["saldo"])}')
            return
        row=Frame(self.mensal_box);row.pack(anchor='center')
        IconButton(row,'Mês anterior',lambda:self.trocar_mes(-1),'back').pack(side='left')
        titulo=texto(row,f'{MESES[self.mes.month-1]} {self.mes.year}',size=18,bold=True,anchor='center',width=22);titulo.pack(side='left',padx=12)
        IconButton(row,'Próximo mês',lambda:self.trocar_mes(1),'next').pack(side='left')
        valores=texto(self.mensal_box,f'Previsto {moeda(r["total"])}     ·     Pago {moeda(r["pago"])}     ·     Falta {moeda(r["saldo"])}',size=12,anchor='center');valores.pack(fill='x',pady=12)
        acoes=Frame(self.mensal_box);acoes.pack(anchor='center')
        IconButton(acoes,'Mês atual',self.mes_atual,'calendar').pack(side='left',padx=3)
        IconButton(acoes,'Sobre este mês',self.sobre_mes,'info').pack(side='left',padx=3)
        self.mes_widgets=(titulo,valores)

    def sobre_mes(self):
        r=self.resumo_mes
        self.informacoes(f'{MESES[self.mes.month-1]} {self.mes.year}',[
            ('Parcelas',r['quantidade']),('Descontos',moeda(r['descontos'])),
            ('Atrasos anteriores',moeda(r['atrasados_anteriores']))],
            'O resumo agrupa as parcelas pelo vencimento. Antecipações já quitadas contam no mês do vencimento original.')

    def trocar_mes(self,delta):
        year,month=divmod(self.mes.year*12+self.mes.month-1+delta,12)
        if 1<=year<=9999:
            self.mes=date(year,month+1,1);self.atualizar_mes()

    def mes_atual(self):
        self.mes=date.today().replace(day=1);self.atualizar_mes()

    def criar_popup(self,titulo,ao_fechar=None):
        if self.popup and self.popup.winfo_exists(): self.popup.cancelar()
        self.popup=Popup(self.janela,titulo,ao_fechar)
        IconButton(self.popup.footer,'Fechar',self.popup.cancelar,'close').pack(side='left')
        return self.popup.body

    def fechar_popup(self):
        if self.popup and self.popup.winfo_exists(): self.popup.fechar()
        self.popup=None

    def erro(self,titulo,erro):
        parent=self.popup if self.popup and self.popup.winfo_exists() else self.janela
        messagebox.showwarning(titulo,str(erro),parent=parent)

    def nova_compra(self):
        self.formulario_compra()

    def formulario_compra(self,identificador=None):
        c=next((c for c in self.banco.listar() if c['id']==identificador),None)
        self.editando_compra=identificador
        def rascunho():
            if identificador is None: self.rascunho={k:e.get() for k,e in self.campos.items()}
        form=self.criar_popup('Editar compra' if c else 'Nova compra',rascunho)
        for botao in self.popup.footer.winfo_children(): botao.destroy()
        valores=dict(descricao=c['descricao'],data_compra=self.data(c['data_compra']),valor_base=valor_editavel(c['valor_base']),valor_total=valor_editavel(c['valor_total']),quantidade=str(c['quantidade']),primeiro_vencimento=self.data(c['primeiro_vencimento']),accent=c['accent']) if c else self.rascunho
        valores={**valores,'icone':c['icone'] if c else valores.get('icone','')}
        if c is None and not valores.get('primeiro_vencimento'):
            valores={**valores,'primeiro_vencimento':date.today().strftime('%d/%m/%Y')}
        grid=Frame(form);grid.pack(fill='x')
        grid.columnconfigure(0,minsize=210)
        grid.columnconfigure(1,weight=1)
        self.campos={}
        specs=[('descricao','Descrição'),('data_compra','Data da compra'),('valor_base','Valor sem juros (R$)'),('valor_total','Valor com juros (R$)'),('primeiro_vencimento','Primeiro vencimento'),('quantidade','Parcelas')]
        for i,(key,title) in enumerate(specs):
            texto(grid,title,size=12,bold=True).grid(row=i,column=0,sticky='nw',padx=(0,20),pady=(21,10))
            area=Frame(grid);area.grid(row=i,column=1,sticky='ew',pady=10)
            if key in ('data_compra','primeiro_vencimento'):
                campo=SeletorData(area,valores[key],estilo='Pill.TCombobox')
                campo.pack(fill='x')
            else:
                campo=ttk.Entry(area,justify='center',style='Pill.TEntry',width=8 if key=='quantidade' else 22)
                campo.insert(0,valores[key])
                if key=='quantidade': campo.pack(anchor='w',ipadx=8)
                else: campo.pack(fill='x')
            self.campos[key]=campo
        texto(grid,'Ícone da compra',size=12,bold=True).grid(row=6,column=0,sticky='w',padx=(0,20),pady=10)
        self.campos['icone']=CampoIcone(grid,valores['icone'])
        self.campos['icone'].grid(row=6,column=1,sticky='w',pady=10)
        self.ajuda_formulario('Sem juros? Deixe o total com juros vazio.\nOs valores usam o formato 1.500,50.\nParcelas pagas são preservadas; alterações de valores ou prazo recalculam as pendentes.\nEscolha um ícone da biblioteca Tabler. A coleção está disponível sem internet.')
        texto(grid,'Cor da carta',size=12,bold=True).grid(row=7,column=0,sticky='w',padx=(0,20),pady=10)
        self.campos['accent']=CampoCor(grid,valores.get('accent','Branco'))
        self.campos['accent'].grid(row=7,column=1,sticky='ew',pady=10)
        if c: texto(form,'Alterar valores ou prazo recalcula apenas as parcelas pendentes.',muted=True,wraplength=680,justify='center').pack(anchor='center',pady=10)
        IconButton(self.popup.footer,'Salvar compra' if c else 'Cadastrar compra',self.salvar,'check',width=160,pill=True).pack(anchor='center')
        self.campos['descricao'].focus_set()

    def salvar(self):
        try: self.banco.salvar({k:e.get() for k,e in self.campos.items()},self.editando_compra)
        except (ValueError,sqlite3.Error) as erro:
            self.erro('Confira a compra',erro);return
        i=self.editando_compra
        if i is None: self.rascunho=self.padrao()
        self.fechar_popup()
        self.compra(i) if i is not None else self.home()

    def compra(self,identificador):
        if self.limpar_tela(('compra',identificador)): return
        self.compra_id=identificador
        c=next(c for c in self.banco.listar() if c['id']==identificador)
        r=next(c for c in calcular(self.banco)['compras'] if c['id']==identificador)
        self.cabecalho(c['descricao'],voltar=self.home,
            acao=None if c['cancelada'] else ('Editar compra',lambda:self.formulario_compra(identificador)),
            info=lambda:self.sobre_compra(identificador))
        self.cards(self.page,[('Saldo restante',moeda(r['saldo']),''),('Valor pago',moeda(r['pago']),''),('Juros pagos',moeda(r['juros_pagos']),'')],centralizado=True)
        box=self.painel()
        texto(box,'Parcelas',size=25,bold=True).pack(anchor='center',pady=(0,18))
        self.lista_parcelas=TabelaParcelas(box,self.banco.parcelas(identificador),c['cancelada'],self.parcela,pagar=self.pagar_parcela)
        self.lista_parcelas.pack(fill='x')
        Button(self.page,'Atualizar reembolso' if c['cancelada'] else 'Cancelar compra',self.formulario_cancelamento).pack(anchor='center',pady=(18,12))

    def sobre_compra(self,identificador):
        c=next(c for c in self.banco.listar() if c['id']==identificador)
        r=next(c for c in calcular(self.banco)['compras'] if c['id']==identificador)
        dados=[('Situação',r['situacao']),('Data da compra',self.data(c['data_compra'])),
            ('Primeiro vencimento',self.data(c['primeiro_vencimento'])),
            ('Valor sem juros',moeda(c['valor_base'])),('Total contratado',moeda(c['valor_total'])),
            ('Parcelas',f'{c["quantidade"]} no total · {r["quitadas"]} quitadas · {r["faltam"]} restantes')]
        dados.append(('Ícone',nome_icone(c['icone'])))
        if c['cancelada']: dados.append(('Reembolso registrado',moeda(c['reembolso'])))
        self.informacoes('Sobre a compra',dados,
            'Os juros pagos são uma estimativa proporcional. Descontos reduzem primeiro os juros da parcela.',c['descricao'])

    def formulario_cancelamento(self):
        c=next(c for c in self.banco.listar() if c['id']==self.compra_id)
        body=self.criar_popup('Atualizar reembolso' if c['cancelada'] else 'Cancelar compra')
        pago=sum(p['valor_pago'] or 0 for p in self.banco.parcelas(self.compra_id))
        texto(body,f'Pago nesta compra: {moeda(pago)}',size=16,bold=True).pack(anchor='center',pady=10)
        texto(body,'A compra permanece no histórico e deixa de gerar cobranças pendentes.',muted=True,wraplength=680,justify='center').pack(anchor='center',pady=10)
        form=Frame(body);form.pack(fill='x')
        self.reembolso_status=choice_field(form,'Recebeu reembolso?',['Não','Sim'],'Sim' if c['reembolso'] else 'Não',0,0)
        self.reembolso_valor=field(form,'Valor reembolsado (R$)',valor_editavel(c['reembolso']),0,1)
        Button(self.popup.footer,'Confirmar',self.cancelar_compra).pack(side='right')

    def cancelar_compra(self):
        valor=self.reembolso_valor.get() if self.reembolso_status.get()=='Sim' else '0'
        try:
            if self.reembolso_status.get()=='Sim': dinheiro(valor)
            self.banco.cancelar(self.compra_id,valor)
        except (ValueError,sqlite3.Error) as erro:
            self.erro('Confira o cancelamento',erro);return
        self.fechar_popup();self.compra(self.compra_id)

    def parcela(self,identificador):
        if self.limpar_tela(('parcela',identificador)): return
        self.parcela_id=identificador
        p=self.banco.parcela(identificador);self.compra_id=p['compra_id']
        c=next(c for c in self.banco.listar() if c['id']==self.compra_id)
        self.cabecalho(f'Parcela {p["numero"]} de {c["quantidade"]}',c['descricao'],lambda:self.compra(p['compra_id']),info=lambda:self.sobre_parcela(identificador))
        self.cards(self.page,[('Valor previsto',moeda(p['valor']),'Vencimento '+self.data(p['vencimento'])),('Situação','Cancelada' if c['cancelada'] and not p['data_pagamento'] else situacao(p),'Pagamento '+self.data(p['data_pagamento'])),('Valor pago',moeda(p['valor_pago'] or 0),'Desconto '+moeda(p['valor']-p['valor_pago'] if p['data_pagamento'] else 0))])
        if c['cancelada']:
            texto(self.page,'Compra cancelada',muted=True).pack(anchor='center',pady=18);return
        texto(self.page,'Vencimento: '+self.data(p['vencimento']),muted=True).pack(anchor='center',pady=14)
        box=Frame(self.page);box.pack(anchor='center',pady=14)
        if p['data_pagamento']:
            Button(box,'Desfazer pagamento',self.desfazer).pack(anchor='center')
        else:
            Button(box,'Registrar pagamento',self.formulario_pagamento,primary=True).pack(side='left',padx=5)
            IconButton(box,'Alterar vencimento',self.formulario_vencimento,'calendar').pack(side='left',padx=5)

    def sobre_parcela(self,identificador):
        p=self.banco.parcela(identificador)
        self.informacoes('Sobre a parcela',[
            ('Parcela',p['numero']),('Vencimento',self.data(p['vencimento'])),
            ('Pagamento',self.data(p['data_pagamento'])),('Valor previsto',moeda(p['valor'])),
            ('Valor pago',moeda(p['valor_pago'] or 0)),
            ('Desconto',moeda(p['valor']-p['valor_pago'] if p['data_pagamento'] else 0))],
            'Pagamento antes do vencimento é antecipação. Para corrigir um pagamento, desfaça o registro e informe os dados novamente.')

    def pagar_parcela(self,identificador):
        self.parcela(identificador)
        self.formulario_pagamento()

    def formulario_pagamento(self):
        p=self.banco.parcela(self.parcela_id)
        body=self.criar_popup('Registrar pagamento')
        form=Frame(body);form.pack(fill='x')
        self.pagamento_data=date_field(form,'Data do pagamento',date.today().strftime('%d/%m/%Y'),0,0)
        self.pagamento_valor=field(form,'Valor efetivamente pago (R$)',valor_editavel(p['valor']),0,1)
        texto(body,'Valor menor quita a parcela com desconto, não como pagamento parcial.',muted=True,wraplength=680,justify='center').pack(anchor='center',pady=20)
        self.ajuda_formulario('Pagamento antes do vencimento é antecipação. Informe a data e o valor efetivamente pago. Um valor menor quita a parcela inteira com desconto.')
        Button(self.popup.footer,'Registrar quitação',self.pagar).pack(side='right')

    def pagar(self):
        p=self.banco.parcela(self.parcela_id)
        texto_valor=self.pagamento_valor.get().strip()
        try:
            valor=0 if texto_valor in ('0','0,0','0,00') else dinheiro(texto_valor)
            data=ler_data(self.pagamento_data.get())
            if data>date.today() or data.isoformat()<p['data_compra']: raise ValueError('O pagamento deve ocorrer entre a data da compra e hoje.')
            if valor>p['valor']: raise ValueError('Informe o valor previsto ou menor, com desconto.')
            if valor<p['valor'] and not messagebox.askyesno('Quitar com desconto',f'Quitar por {moeda(valor)}, com desconto de {moeda(p["valor"]-valor)}?',parent=self.popup): return
            self.banco.pagar(self.parcela_id,self.pagamento_data.get(),texto_valor)
        except (ValueError,sqlite3.Error) as erro:
            self.erro('Confira o pagamento',erro);return
        self.fechar_popup();self.parcela(self.parcela_id)

    def desfazer(self):
        if not messagebox.askyesno('Desfazer pagamento','Remover o registro e deixar esta parcela pendente?',parent=self.janela): return
        try: self.banco.desfazer(self.parcela_id)
        except (ValueError,sqlite3.Error) as erro:
            self.erro('Pagamento',erro);return
        self.parcela(self.parcela_id)

    def formulario_vencimento(self):
        p=self.banco.parcela(self.parcela_id)
        body=self.criar_popup('Alterar vencimento')
        form=Frame(body);form.pack(fill='x')
        self.vencimento_campo=date_field(form,'Novo vencimento',self.data(p['vencimento']))
        Button(self.popup.footer,'Salvar vencimento',self.vencimento).pack(side='right')

    def vencimento(self):
        try: self.banco.vencimento(self.parcela_id,self.vencimento_campo.get())
        except (ValueError,sqlite3.Error) as erro:
            self.erro('Confira o vencimento',erro);return
        self.fechar_popup();self.parcela(self.parcela_id)

    def fechar(self):
        if self.transicao_job:
            self.janela.after_cancel(self.transicao_job)
        self.fechar_popup();self.banco.fechar();self.janela.destroy()


if __name__=='__main__':
    root=tk.Tk()
    try:
        banco=Banco(PASTA/'dados'/'compras.sqlite3')
        Aplicativo(root,banco)
    except sqlite3.Error as erro:
        messagebox.showerror('Erro ao abrir os dados',str(erro),parent=root)
        root.destroy()
    else: root.mainloop()

