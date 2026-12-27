"""Finanças locais: consultas e formulários na mesma janela."""
import fonte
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
from tkinter import font as tkfont
from material_ui import Frame, TEXT, SURFACE, PINK, MUTED
from avisos import messagebox
from modelo import Banco, moeda, valor_editavel, situacao, quando, dinheiro, ler_data
from resumo import calcular, mensal, panorama, mes_por_compra, meses_por_compra, vencido_antes
from assinaturas import Assinaturas, proximas
from assinaturas_ui import TelaAssinaturas
from ui_basica import field, table, date_field, choice_field, SeletorData
from tabela_parcelas import TabelaParcelas
from icones_compras import CampoIcone, nome_icone
from acentos import CampoCor, sugerir, viva
from identidade_ui import Historico, inicial
from editorial_ui import Abre, Lista, destaque, detalhes_em_lista, proxima_parcela
from cartoes import CORES_CARTAO, fatura_sugerida, primeira_fatura
from cartoes_ui import Carrossel, AlternadorModo, CampoCartao, cartao_e_dia, formulario_cartao, gerenciar_cartoes, vence_no_dia
from material_ui import BG, aplicar, texto, tintas, Button, Panel, Scrollbar, RolagemCanvas, IconButton, vincular_rolagem, Animacao, aparecer
from abertura import Abertura, Marca
from avisos_rapidos import AvisoRapido
from folha import Folha, Faixa
from movimento import palco, misturar as misturar_cor, MOLA_FIRME, PADRAO, SAIDA, ENTRADA, CURTO, cubica, tween, reduzido

# Ordem das seções no menu: define para que lado a página nova desliza.
ORDEM_SECOES = {'inicio':0,'home':1,'compra':1,'parcela':1,'assinaturas':2,'assinatura':2}

MESES = ('Janeiro','Fevereiro','Março','Abril','Maio','Junho','Julho','Agosto','Setembro','Outubro','Novembro','Dezembro')


class PaginaRolavel(tk.Frame):
    """Cada página mantém a própria área de rolagem e a barra correspondente."""
    def __init__(self, parent, rota, versao, cor=BG):
        super().__init__(parent, bg=cor)
        self.cor = cor
        self.rota = rota
        self.versao = versao
        self.estado = {}
        self.canvas = tk.Canvas(self, bg=cor, highlightthickness=0)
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
    """Traço de carregamento: um brilho percorre a linha enquanto a página monta,
    e ela se recolhe quando a nova tela aparece."""
    LARGURA_BRILHO = 260

    def __init__(self,parent):
        super().__init__(parent,bg=BG,takefocus=False)
        self.traco=tk.Canvas(self,bg=PINK,highlightthickness=0,bd=0,height=3)
        self.job=None
        self.brilho=None
        self.faixas=[]
        self.bind('<Destroy>',self.encerrar,add='+')

    def encerrar(self,event=None):
        if event is not None and event.widget is not self: return
        if self.job is not None:
            self.job.cancelar()
            self.job=None
        self.parar_brilho()
        if event is None:
            self.place_forget()

    def parar_brilho(self):
        if self.brilho is not None:
            self.brilho.cancelar()
            self.brilho=None

    def desenhar_brilho(self):
        """Faixa em degradê (claro no meio) que desliza pela linha em loop."""
        self.traco.delete('all')
        self.faixas=[]
        passos=26
        largura=self.LARGURA_BRILHO/passos
        for i in range(passos):
            # Perfil em sino: transparente nas bordas, quase creme no centro.
            d=abs(i-(passos-1)/2)/((passos-1)/2)
            forca=(1-d*d)**2*0.75
            self.faixas.append(self.traco.create_rectangle(i*largura,0,(i+1)*largura+1,3,
                outline='',fill=misturar_cor(PINK,TEXT,forca)))

    def iniciar_brilho(self):
        self.parar_brilho()
        if reduzido(self): return
        self.desenhar_brilho()
        posicao=[-self.LARGURA_BRILHO]
        def volta():
            if not self.winfo_exists() or not self.winfo_manager(): return
            inicio=-self.LARGURA_BRILHO
            fim=max(1,self.traco.winfo_width())
            def quadro(t):
                x=inicio+(fim-inicio)*t
                self.traco.move('all',x-posicao[0],0)
                posicao[0]=x
            def recomecar():
                self.traco.move('all',inicio-posicao[0],0)
                posicao[0]=inicio
                volta()
            self.brilho=tween(self,0.9,quadro,PADRAO,ao_fim=recomecar)
        volta()

    def cobrir(self):
        self.encerrar()
        self.traco.place(relwidth=1,relheight=1)
        self.place(relx=1,y=0,anchor='ne',relwidth=1,height=3)
        self.lift()
        self.iniciar_brilho()

    def revelar(self):
        self.lift()
        def fim():
            self.job=None
            self.parar_brilho()
            self.place_forget()
        # Recolhe para a direita com desaceleração longa.
        self.job=tween(self,0.22,lambda t:self.place_configure(relwidth=1-t),cubica,ao_fim=fim)
        if not self.job.ativo: self.job=None


class Neblina:
    """Camada da cor do fundo sobre as páginas, com opacidade real de janela.

    Widgets Tk não têm transparência; uma janela sem bordas tem. Ela cobre só a
    área das páginas, então a navegação e a página publicada não são alteradas
    durante o movimento: nenhum <Configure>, nenhuma reorganização.
    """
    def __init__(self,area):
        self.area=area
        self.topo=0  # A partir de que altura da área ela cobre.
        self.cor=BG
        self.opacidade=0.0
        self.janela=None

    def criar(self):
        if self.janela is not None and self.janela.winfo_exists():
            return self.janela
        janela=self.janela=tk.Toplevel(self.area,bg=BG,takefocus=False)
        janela.withdraw()
        janela.overrideredirect(True)
        janela.transient(self.area.winfo_toplevel())
        try:
            janela.attributes('-alpha',0.0)
        except tk.TclError:
            pass
        if janela._windowingsystem=='aqua':
            try:
                # O macOS contorna a janela com um fio e uma sombra, visíveis no topo da névoa.
                janela.tk.call('::tk::unsupported::MacWindowStyle','style',janela,'plain','noShadow')
            except tk.TclError:
                pass
        return janela

    def posicionar(self):
        janela=self.criar()
        a,topo=self.area,self.topo
        janela.geometry(f'{max(1,a.winfo_width())}x{max(1,a.winfo_height()-topo)}+{a.winfo_rootx()}+{a.winfo_rooty()+topo}')

    def tingir(self,cor):
        """A névoa já vem na cor da página que vai revelar."""
        self.cor=cor
        self.criar().configure(bg=cor)

    def definir(self,valor):
        self.opacidade=valor
        if valor<=0:
            if self.janela is not None and self.janela.winfo_exists():
                self.janela.withdraw()
            return
        janela=self.criar()
        try:
            janela.attributes('-alpha',valor)
        except tk.TclError:
            pass
        if janela.state()=='withdrawn':
            self.posicionar()
            janela.deiconify()
            # Sem foco: o teclado continua na janela principal.
            janela.lift(self.area.winfo_toplevel())

    def animar(self,destino,duracao,depois=None,quadro_extra=None):
        """Devolve o efeito, que pode ser cancelado no meio.

        quadro_extra(t) recebe o progresso bruto (0..1) do mesmo relógio: o
        deslize da página nova anda exatamente junto com a névoa.
        """
        origem=self.opacidade
        def quadro(t):
            # Saída rápida e entrada que desacelera longamente.
            curva=t*t*(3-2*t) if destino>origem else 1-(1-t)**3
            self.definir(origem+(destino-origem)*curva)
            if quadro_extra:
                quadro_extra(t)
        return tween(self.area,duracao,quadro,lambda t:t,ao_fim=depois)


class Aplicativo:
    def __init__(self, janela, banco, abertura=False):
        self.janela,self.banco=janela,banco
        self.abertura=None
        self.abrindo=False
        self.pagina_em_espera=None
        self.assinaturas_banco=Assinaturas(banco.conexao)
        arquivo_banco=banco.conexao.execute('PRAGMA database_list').fetchone()[2]
        self.preferencias_path=Path(arquivo_banco).with_name('preferencias-ui.json') if arquivo_banco else None
        self.preferencias={}
        if self.preferencias_path:
            try:
                dados=json.loads(self.preferencias_path.read_text(encoding='utf-8'))
                if isinstance(dados,dict):self.preferencias=dados
            except (OSError,ValueError):pass
        self.origem_agenda=None
        self.mostrar_quitadas=self.preferencias.get('mostrar_quitadas') is True
        self.mes=date.today().replace(day=1)
        self.periodo_inicio=self.mes
        self.rascunho=self.padrao()
        self.rota=None
        self.folha=None  # Folha ou Faixa aberta sobre a página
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
        janela.geometry('1200x860');janela.minsize(680,560)
        janela.protocol('WM_DELETE_WINDOW',self.fechar)
        janela.bind('<Destroy>',self.cancelar_transicao,add='+')
        self.criar_navegacao()
        self.area_paginas=tk.Frame(janela,bg=BG)
        self.area_paginas.pack(fill='both',expand=True)
        self.neblina=Neblina(self.area_paginas)
        self.veu=Neblina(self.area_paginas)  # A névoa que troca só o conteúdo (lista ou cartões).
        self.troca_modo=self.efeito_veu=None
        self.cortina=TransicaoPagina(self.area_paginas)
        self.pagina=None
        vincular_rolagem(janela,self.rolar)
        self.vincular_atalhos()
        self.inicio()
        # A janela inteira acende ao abrir o app.
        aparecer(janela,duracao=0.5)
        if abertura:
            self.tocar_abertura()

    def vincular_atalhos(self):
        """Cmd no Mac, Ctrl nos outros: 1, 2 e 3 trocam de seção, N cadastra, Esc volta."""
        tecla='Command' if self.janela.tk.call('tk','windowingsystem')=='aqua' else 'Control'
        def nova():
            self.nova_assinatura() if self.rota in ('assinaturas','assinatura') else self.nova_compra()
        for sequencia,acao in ((f'<{tecla}-Key-1>',self.inicio),(f'<{tecla}-Key-2>',self.home),
                (f'<{tecla}-Key-3>',self.abrir_assinaturas),(f'<{tecla}-n>',nova),('<Escape>',self.voltar_tecla)):
            def atalho(event,acao=acao):
                if not self.abrindo and event.widget.winfo_toplevel() is self.janela and not self.janela.grab_current():
                    acao()
                    return 'break'
            self.janela.bind(sequencia,atalho)

    def voltar_tecla(self):
        if self.folha:
            self.sair_da_folha();return
        voltar=getattr(self.pagina,'voltar',None)
        if voltar: voltar()

    def tocar_abertura(self):
        """Logo animado sobre o app; a cascata da primeira página espera ele sair."""
        if self.abrindo:
            return
        # Marcado antes de criar: Abertura mede a janela com update_idletasks,
        # e isso já pode exibir a primeira página.
        self.abrindo=True
        self.abertura=Abertura(self.janela,destino=self.destino_abertura,
            topo=lambda:self.sidebar.winfo_height()+1,ao_fim=self.fim_abertura)

    def destino_abertura(self):
        self.janela.update_idletasks()
        mx,my=self.marca.centro(self.janela)
        t=self.titulo if self.titulo.winfo_manager() else self.marca
        nx=t.winfo_rootx()-self.janela.winfo_rootx()+t.winfo_width()/2
        ny=t.winfo_rooty()-self.janela.winfo_rooty()+t.winfo_height()/2
        # O título é ancorado pela linha de base na coreografia.
        fonte=tkfont.Font(font=self.titulo.cget('font'))
        ny+=(fonte.metrics('ascent')-fonte.metrics('descent'))/2
        return {'marca':(mx,my,self.marca.lado),'nome':(nx,ny,fonte.actual('size'))}

    def fim_abertura(self):
        self.abrindo=False
        pagina,self.pagina_em_espera=self.pagina_em_espera,None
        if pagina is not None and pagina.winfo_exists():
            palco(self.janela).revelar(pagina,atraso=0.0)

    def criar_navegacao(self):
        # tk, não ttk: mudar um estilo ttk a cada quadro redesenha a janela inteira.
        self.sidebar=tk.Frame(self.janela,bg=BG,padx=28,pady=6)
        self.sidebar.surface_color=BG
        self.sidebar.pack(fill='x')
        self.marca=Marca(self.sidebar,lado=30,bg=BG,ao_clicar=self.tocar_abertura)
        self.marca.pack(side='left',padx=(0,8))
        self.titulo=tk.Label(self.sidebar,text='finanças.',font=(fonte.SERIFA,24,'italic'),fg=TEXT,bg=BG)
        self.titulo.pack(side='left',padx=(0,32))
        self.nav_buttons={}
        self.secao_selecionada=None
        for key,title,command in [('inicio','Visão geral',self.inicio),('home','Compras',self.home),('assinaturas','Assinaturas',self.abrir_assinaturas)]:
            button=Button(self.sidebar,title,command,width=145,
                icon='wallet' if key=='home' else 'repeat' if key=='assinaturas' else 'calendar',
                fill=BG,ink=TEXT,hover_color=SURFACE,pill=True)
            button.pack(side='left',padx=2)
            self.nav_buttons[key]=button
        self.linha_menu=tk.Frame(self.janela,bg=PINK,height=1)
        self.linha_menu.pack(fill='x')
        self.cor_menu=self.cor_menu_exibida=BG
        def adaptar(event):
            # Janela estreita: o nome sai e a marca, que continua clicável, fica.
            if event.width<780 and self.titulo.winfo_manager():
                self.titulo.pack_forget()
            elif event.width>=780 and not self.titulo.winfo_manager():
                self.titulo.pack(side='left',padx=(0,32),after=self.marca)
        self.sidebar.bind('<Configure>',adaptar)

    def atualizar_navegacao(self,rota):
        secao=rota[0] if isinstance(rota,tuple) else rota
        secao='assinaturas' if secao=='assinatura' else 'home' if secao in ('compra','parcela') else secao
        if secao==self.secao_selecionada: return
        for key in (self.secao_selecionada,secao):
            if key is None: continue
            button=self.nav_buttons[key]
            t=tintas(self.cor_menu)
            button.cores(self.cor_selecao(self.cor_menu) if key==secao else self.cor_menu,t.texto,self.cor_realce(self.cor_menu),animar=True)
        self.secao_selecionada=secao

    @staticmethod
    def cor_selecao(cor):
        return PINK if cor==BG else tintas(cor).realce

    @staticmethod
    def cor_realce(cor):
        return SURFACE if cor==BG else tintas(cor).botao

    def tingir_menu(self,cor):
        """O menu troca para a cor da página nova junto com a névoa."""
        if cor==self.cor_menu: return
        origem,self.cor_menu=self.cor_menu_exibida,cor
        if getattr(self,'tinta_menu',None): self.tinta_menu.cancelar()
        selecao=(self.cor_selecao(origem),self.cor_selecao(cor))
        linha=(PINK if origem==BG else tintas(origem).borda,PINK if cor==BG else tintas(cor).borda)
        textos=(tintas(origem).texto,tintas(cor).texto)
        def quadro(t):
            atual=self.cor_menu_exibida=misturar_cor(origem,cor,t) if t<1 else cor
            ink=textos[t>=.5]
            self.sidebar.configure(bg=atual)
            self.sidebar.surface_color=atual
            self.marca.configure(bg=atual)
            self.titulo.configure(bg=atual,fg=ink)
            self.linha_menu.configure(bg=misturar_cor(*linha,t))
            for key,button in self.nav_buttons.items():
                fill=misturar_cor(*selecao,t) if key==self.secao_selecionada else atual
                button.tingir(atual,fill,ink,self.cor_realce(cor))
        self.tinta_menu=tween(self.janela,0.24,quadro,PADRAO)

    def rolar(self,event,*,pixels=None):
        if self.tela_visivel and event.widget.winfo_class() not in ('Treeview','TCombobox'):
            if isinstance(self.folha,Folha):
                return self.folha.rolagem.roda(event,pixels=pixels)
            return self.tela_visivel.rolagem.roda(event,pixels=pixels)

    @staticmethod
    def padrao():
        return dict(descricao='',data_compra=date.today().strftime('%d/%m/%Y'),valor_base='',valor_total='',quantidade='1',primeiro_vencimento='',accent='',icone='',cartao='')

    @staticmethod
    def data(valor):
        return date.fromisoformat(valor).strftime('%d/%m/%Y') if valor else '—'

    def versao_tela(self,rota):
        # total_changes cobre gravações locais; data_version detecta outra conexão.
        return (self.banco.conexao.total_changes,
            self.banco.conexao.execute('PRAGMA data_version').fetchone()[0],date.today(),
            self.mes if rota=='home' else self.periodo_inicio if rota=='inicio' else None,
            self.mostrar_quitadas if rota=='home' else None)

    def estado_tela(self):
        nomes={'home':('geral','lista','mensal_box','resumo_mes','mes_widgets','carrossel_compras'),
               'compra':('compra_id','lista_parcelas'),'parcela':('parcela_id','compra_id')}.get(self.rota,())
        estado={nome:getattr(self,nome) for nome in nomes if hasattr(self,nome)}
        if self.rota=='assinaturas' and hasattr(self,'tela_assinaturas'):
            estado['_lista_assinaturas']=self.tela_assinaturas.lista
        return estado

    def restaurar_estado(self,estado):
        for nome,valor in estado.items():
            if nome=='_lista_assinaturas': self.tela_assinaturas.lista=valor
            else: setattr(self,nome,valor)

    def cancelar_transicao(self,event=None):
        if event is not None and event.widget != self.janela: return
        if self.transicao_job:
            if isinstance(self.transicao_job,str): self.janela.after_cancel(self.transicao_job)
            else: self.transicao_job.cancelar()
            self.transicao_job=None

    def enevoar(self,destino,duracao,depois=None,quadro_extra=None):
        """A névoa das páginas ocupa transicao_job, para uma navegação nova a interromper."""
        def fim():
            self.transicao_job=None
            if depois: depois()
        self.transicao_job=self.neblina.animar(destino,duracao,fim,quadro_extra)

    def limpar_tela(self,rota,cor=BG):
        """`cor`: a página inteira nesse tom; o menu acompanha."""
        self.concluir_troca()
        if self.folha: self.folha.cancelar()
        if rota!=self.origem_agenda:
            self.origem_agenda=None
        versao=self.versao_tela(rota)
        if self.pagina and rota==self.chave_tela and versao==self.pagina.versao:
            return True
        if rota!=self.chave_tela: self.fechar_aviso()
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
        animar=anterior is not None and rota!=anterior.rota and not self.janela.movimento_reduzido
        self.deslize=self.direcao(anterior.rota if anterior else None,rota) if animar else None
        if animar:
            self.atualizar_navegacao(rota)
            self.cortina.cobrir()
            self.cortina.update_idletasks()
        if not reutilizada:
            if pagina and pagina is not anterior:
                pagina.destroy()
            pagina=PaginaRolavel(self.area_paginas,rota,versao,cor)
        else:
            self.restaurar_estado(pagina.estado)
        self.pagina=pagina
        self.canvas,self.page,self.page_id=pagina.canvas,pagina.page,pagina.item
        self.chave_tela=rota
        self.rota=secao
        self.atualizar_navegacao(rota)
        self.tingir_menu(pagina.cor)
        self.preparando=pagina is not anterior
        if self.preparando:
            # Listas montadas agora esperam a página aparecer para entrar em cascata.
            palco(self.janela).ocultar(pagina)
            if anterior:
                pagina.lower(anterior)
            pagina.place(x=0,y=0,relwidth=1,relheight=1)
            # Um timer, não after_idle: com a página anterior ainda animando, o ocioso nunca chegava.
            self.transicao_job=self.janela.after(1,self.exibir_tela)
        return reutilizada

    @staticmethod
    def direcao(origem,destino):
        """Deslocamento inicial da página nova: entrar num detalhe vem da direita,
        voltar vem da esquerda; trocar de seção segue a ordem do menu."""
        if origem is None: return (0,28)
        prof=lambda r:1 if isinstance(r,tuple) else 0
        secao=lambda r:r[0] if isinstance(r,tuple) else r
        if prof(destino)!=prof(origem):
            return (56 if prof(destino)>prof(origem) else -56,0)
        a,b=ORDEM_SECOES.get(secao(origem),0),ORDEM_SECOES.get(secao(destino),0)
        if a!=b: return (64 if b>a else -64,0)
        return (0,28)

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
        if self.cortina.winfo_manager() and self.neblina.opacidade<1:
            # Primeiro a tela atual se dissolve no fundo; a troca acontece encoberta.
            self.neblina.tingir(pagina.cor)
            self.enevoar(1,0.09,self.trocar_tela)
            return
        if self.neblina.opacidade>=1: self.neblina.tingir(pagina.cor)
        self.trocar_tela()

    def trocar_tela(self):
        self.transicao_job=None
        pagina=self.pagina
        if pagina is not self.pagina or not pagina.winfo_exists():
            return
        anterior=self.tela_visivel
        # Uma página interrompida no meio do deslize volta ao lugar ao ser reusada.
        pagina.canvas.coords(pagina.item,0,0)
        if self.cortina.winfo_manager():
            pagina.lower(self.cortina)
            self.cortina.revelar()
        else:
            pagina.lift()
        self.tela_visivel=pagina
        self.preparando=False
        if isinstance(self.folha,Folha): self.trazer_folha()
        elif self.folha:
            self.folha.lift();self.folha.posicionar()
        if anterior:
            if anterior in self.cache_telas.values():
                anterior.place_forget()
            else:
                anterior.destroy()
        while len(self.cache_telas)>5:
            _,antiga=self.cache_telas.popitem(last=False)
            antiga.destroy()
        deslize=getattr(self,'deslize',None)
        self.deslize=None
        if self.neblina.opacidade>0:
            # Deixa o Tk pintar a nova página antes de começar a revelá-la.
            self.janela.update_idletasks()
            # As listas começam a cascata enquanto a névoa ainda se dissolve.
            palco(self.janela).revelar(pagina,atraso=0.02)
            quadro=None
            if deslize and deslize!=(0,0):
                dx,dy=deslize
                canvas,item=pagina.canvas,pagina.item
                canvas.coords(item,dx,dy)
                def quadro(t):
                    if not canvas.winfo_exists(): return
                    # Mola firme: chega com um assentamento quase imperceptível.
                    resto=1-MOLA_FIRME(t)
                    canvas.coords(item,round(dx*resto),round(dy*resto))
            self.enevoar(0,0.30 if quadro else 0.22,quadro_extra=quadro)
        elif anterior is None and self.abrindo:
            # A primeira página entra em cascata quando a cortina da abertura sobe.
            self.pagina_em_espera=pagina
        else:
            palco(self.janela).revelar(pagina,atraso=None if anterior is not None else 0.0)

    def cabecalho(self,titulo,subtitulo='',voltar=None,acao=None,info=None,extra=None,modo=None):
        self.pagina.voltar=voltar
        topo=Frame(self.page);topo.pack(fill='x',pady=(0,6 if subtitulo else 14))
        self.pagina.topo=topo
        topo.columnconfigure(1,weight=1)
        if voltar: IconButton(topo,'Voltar',voltar,'back').grid(row=0,column=0,padx=(0,10))
        acoes=Frame(topo);acoes.grid(row=0,column=2,sticky='e')
        if info: IconButton(acoes,'Informações',info,'info').pack(side='right')
        if acao: Button(acoes,acao[0],acao[1],primary=True).pack(side='right',padx=(0,8))
        if extra: IconButton(acoes,extra[0],extra[1],extra[2]).pack(side='right',padx=(0,8))
        if modo: self.alternador(acoes,*modo)
        if not titulo: return  # O nome fica na abertura colorida da página.
        letra=tkfont.Font(self.janela,family=fonte.SERIFA,size=28)
        label=texto(topo,titulo,justify='left',anchor='w',wraplength=800)
        label.configure(font=letra);label.letra=letra
        label.grid(row=0,column=1,sticky='ew')
        def ajustar_titulo(event):
            # O título divide a linha com as ações; se não couber inteiro, ganha uma linha só dele.
            livre=event.width-acoes.winfo_reqwidth()-(62 if voltar else 0)-16
            junto=letra.measure(titulo)<=livre
            if junto: label.grid_configure(row=0,column=1,columnspan=1,pady=0)
            else: label.grid_configure(row=1,column=0,columnspan=3,pady=(8,0))
            label.configure(wraplength=max(1,event.width))
        topo.bind('<Configure>',ajustar_titulo)
        if subtitulo:
            texto(self.page,subtitulo,muted=True,size=12,justify='left',anchor='w',wraplength=800).pack(fill='x',padx=62 if voltar else 0,pady=(0,14))

    def informacoes(self,titulo,dados=(),nota='',ancora=None):
        """Abre logo abaixo da âncora (o topo da página) e empurra o resto; o mesmo botão recolhe."""
        ancora=ancora or self.pagina.topo
        aberto=getattr(ancora,'informacoes',None)
        ancora.informacoes=None
        if aberto is not None and aberto.winfo_exists():
            aberto.destroy()
            if aberto.titulo==titulo: return
        pai=ancora.master
        fundo=str(getattr(pai,'surface_color',BG))
        box=ancora.informacoes=Panel(pai,padding=12,margem=2,color=SURFACE if fundo==BG else tintas(fundo).botao)
        box.titulo=titulo
        def recolher():
            ancora.informacoes=None
            box.destroy()
        corpo=box.body
        corpo.columnconfigure(1,weight=1)
        texto(corpo,titulo,size=15,bold=True).grid(row=0,column=0,columnspan=2,sticky='w')
        IconButton(corpo,'Recolher',recolher,'close').grid(row=0,column=2,sticky='e')
        largos=[]
        curtos=all(len(str(valor))<60 for _,valor in dados)
        for i,(rotulo,valor) in enumerate(dados,1):
            texto(corpo,rotulo,muted=True,wraplength=190,justify='left').grid(row=i,column=0,sticky='nw',padx=(0,24),pady=5)
            label=texto(corpo,str(valor),bold=curtos,justify='left')
            label.grid(row=i,column=1,columnspan=2,sticky='w',pady=5)
            largos.append((label,230))
        if nota:
            label=texto(corpo,nota,muted=True,justify='left')
            label.grid(row=len(dados)+1,column=0,columnspan=3,sticky='w',pady=(10,4))
            largos.append((label,10))
        def quebrar(event):
            for label,recuo in largos: label.configure(wraplength=max(160,min(760,event.width-recuo)))
        corpo.bind('<Configure>',quebrar,add='+')
        box.pack(fill='x',after=ancora,pady=(0,12))
        self.janela.after_idle(self.mostrar_no_rolo,box)

    def mostrar_no_rolo(self,widget):
        """Rola só o necessário para o que acabou de abrir caber na tela."""
        if not widget.winfo_exists(): return
        self.janela.update_idletasks()
        dono=self.folha if isinstance(self.folha,Folha) else self.pagina
        canvas=dono.canvas
        falta=widget.winfo_rooty()+widget.winfo_height()-canvas.winfo_rooty()-canvas.winfo_height()
        folga=widget.winfo_rooty()-canvas.winfo_rooty()
        if falta>0: canvas.yview_scroll(int(max(0,min(falta+12,folga-12))),'units')

    def ajuda_formulario(self,mensagem):
        topo=self.folha.cabecalho
        IconButton(topo,'Ajuda',lambda:self.informacoes('Ajuda',nota=mensagem,ancora=topo),'info').grid(row=0,column=2)

    def painel(self,title=None,parent=None):
        area=Frame(parent or self.page)
        area.pack(fill='x',pady=6)
        if title: texto(area,title,size=18,bold=True).pack(anchor='w',pady=(4,10))
        return area

    def inicio(self):
        if self.limpar_tela('inicio'): return
        hoje=date.today()
        periodo=self.periodo_inicio
        topo=self.pagina.topo=Frame(self.page);topo.pack(fill='x',pady=(0,12))
        tk.Label(topo,text='Visão geral',font=(fonte.SERIFA,30),bg=BG,fg=TEXT).pack(side='left')
        anos={hoje.year-1,hoje.year,hoje.year+1,periodo.year}
        for linha in self.banco.conexao.execute("""
                SELECT substr(data_compra,1,4) FROM compras UNION SELECT substr(vencimento,1,4) FROM parcelas
                UNION SELECT substr(data_pagamento,1,4) FROM parcelas WHERE data_pagamento IS NOT NULL
                UNION SELECT substr(inicio,1,4) FROM assinaturas"""):
            anos.add(int(linha[0]))
        controles=Frame(topo);controles.pack(side='right')
        mes=ttk.Combobox(controles,values=MESES,state='readonly',width=12)
        mes.current(periodo.month-1);mes.pack(side='left')
        ano=ttk.Combobox(controles,values=list(range(min(anos),max(anos)+1)),state='readonly',width=6)
        ano.set(str(periodo.year));ano.pack(side='left',padx=(6,0))
        IconButton(controles,'Como ler os valores',self.ajuda_visao_geral,'info').pack(side='left',padx=(8,0))
        def selecionar(event=None):
            self.periodo_inicio=date(int(ano.get()),mes.current()+1,1)
            self.inicio()
        for campo in (mes,ano):
            campo.bind('<<ComboboxSelected>>',selecionar)
        historico,saldo,do_mes=panorama(self.banco,periodo)
        _,comprado,pago=historico[-1]
        atual=periodo==hoje.replace(day=1)
        limite=periodo.isoformat()[:7]+'-31'
        previstas=[]
        for r in self.assinaturas_banco.listar():
            # O cadastro registra a previsão atual, sem histórico de cobranças de assinatura.
            if periodo<hoje.replace(day=1):
                continue
            datas=proximas(r,max(hoje,periodo),1)
            if datas and datas[0].isoformat()<=limite:
                previstas.append((datas[0].isoformat(),'assinatura',r['id'],r['nome'],r['tipo']+' · cobrança prevista',r['valor'],r['accent'],''))
        self.destaque_do_mes(periodo,do_mes,vencido_antes(self.banco,periodo) if atual else 0,sum(p[5] for p in previstas))
        detalhes_em_lista(self.page,[
            ('Parcelas pagas no mês',moeda(pago)),
            ('Compras no mês',moeda(comprado)),
            ('Total em aberto hoje',moeda(saldo))])
        self.historico_mensal(periodo,historico)
        texto(self.page,'Vencimentos',size=18,bold=True).pack(anchor='w',pady=(6,10))
        agenda=previstas
        parcelas=self.banco.conexao.execute("""
            SELECT p.id,p.vencimento,p.valor,p.numero,c.descricao,c.quantidade,c.accent,c.icone
            FROM parcelas p JOIN compras c ON c.id=p.compra_id
            WHERE p.data_pagamento IS NULL AND c.cancelada=0 AND p.vencimento BETWEEN ? AND ?
            ORDER BY p.vencimento,p.id""",('0001-01-01' if atual else periodo.isoformat(),limite))
        for p in parcelas:
            dia=p['vencimento']
            estado=quando(dia,hoje)
            estado=estado+' · ' if estado else ''
            agenda.append((dia,'parcela',p['id'],p['descricao'],estado+f'Parcela {p["numero"]} de {p["quantidade"]}',p['valor'],p['accent'],p['icone']))
        lista=self.pagina.agenda=Lista(self.page)
        agenda.sort()
        def mostrar_lote():
            inicio=len(lista.itens)
            for dia,tipo,ident,nome,sub,valor,cor,icone in agenda[inicio:inicio+30]:
                lista.linha((tipo,ident),nome,sub,self.data(dia),moeda(valor),cor,icone,
                    lambda t=tipo,i=ident:self.abrir_da_agenda(t,i),
                    letra=inicial(nome) if tipo=='assinatura' else '',atrasada=dia<hoje.isoformat())
            if len(lista.itens)==len(agenda):
                mais.pack_forget()
        mais=Button(self.page,'Mostrar mais vencimentos',mostrar_lote)
        if len(agenda)>30:
            mais.pack(anchor='w',pady=6)
        mostrar_lote()
        if not agenda:
            texto(self.page,'Nenhum vencimento pendente neste mês.',muted=True).pack(anchor='w',pady=(4,12))
            proximos=self.proximos_vencimentos(periodo) if periodo>=hoje.replace(day=1) else []
            if proximos:
                texto(self.page,'Próximos',size=14,bold=True,foreground=MUTED).pack(anchor='w',pady=(4,0))
                adiante=self.pagina.agenda=Lista(self.page)
                for dia,tipo,ident,nome,sub,valor,cor,icone in proximos:
                    adiante.linha((tipo,ident),nome,sub,self.data(dia),moeda(valor),cor,icone,
                        lambda t=tipo,i=ident:self.abrir_da_agenda(t,i),letra=inicial(nome) if tipo=='assinatura' else '')
                return
            acoes=Frame(self.page);acoes.pack(anchor='w')
            Button(acoes,'Nova compra',self.nova_compra).pack(side='left')
            Button(acoes,'Nova assinatura',self.nova_assinatura).pack(side='left',padx=6)

    def destaque_do_mes(self,periodo,falta,atrasado=0,assinaturas=0):
        """Quanto falta pagar no mês, e o que ele não soma."""
        parcelas=mes_por_compra(self.banco,periodo)
        pagas=sum(bool(p['data_pagamento']) for p in parcelas)
        nome=MESES[periodo.month-1].lower()
        contexto=(f'{pagas} de {len(parcelas)} parcelas do mês pagas' if len(parcelas)!=1 else
            'A única parcela do mês está '+('paga' if pagas else 'em aberto')) if parcelas else 'Nenhuma parcela vence neste mês'
        notas=[(f'+ {moeda(atrasado)} vencidos antes',True)] if atrasado else []
        if assinaturas: notas.append((f'+ {moeda(assinaturas)} em assinaturas',False))
        destaque(self.page,f'Falta pagar em {nome}',moeda(falta),contexto,notas=notas)

    def historico_mensal(self,periodo,historico):
        topo=Frame(self.page);topo.pack(fill='x',pady=(18,4))
        texto(topo,'Mês a mês',size=17,bold=True).pack(side='left')
        em_tabela=self.preferencias.get('historico_tabela') is True
        area=Frame(self.page);area.pack(fill='x',pady=(0,8))
        def rotulo(chave,inteiro):
            mes=MESES[int(chave[5:])-1]
            return f'{mes} {chave[:4]}' if inteiro else mes[:3].lower()+(f' {chave[2:4]}' if chave[5:]=='01' else '')
        def escolher(chave):
            self.periodo_inicio=date.fromisoformat(chave+'-01')
            self.inicio()
        def montar():
            for filho in area.winfo_children(): filho.destroy()
            if not em_tabela:
                meses=meses_por_compra(self.banco,periodo)
                for m in meses:
                    for parte in m['partes']: parte['cor']=viva(parte['accent'])
                self.pagina.historico=Historico(area,meses,periodo.isoformat()[:7],rotulo,moeda,escolher)
                self.pagina.historico.pack(fill='x')
                return
            area.columnconfigure(0,weight=1)
            for coluna,titulo in enumerate(('Mês','Compras feitas','Parcelas pagas')):
                texto(area,titulo,muted=True).grid(row=0,column=coluna,sticky='w' if coluna==0 else 'e',padx=8,pady=4)
            for i,(chave,contratado,desembolso) in enumerate(reversed(historico),1):
                for coluna,valor in enumerate((rotulo(chave,True),moeda(contratado),moeda(desembolso))):
                    texto(area,valor,bold=i==1).grid(row=i,column=coluna,sticky='w' if coluna==0 else 'e',padx=8,pady=2)
        def alternar():
            nonlocal em_tabela
            em_tabela=not em_tabela
            self.preferencias['historico_tabela']=em_tabela
            self.salvar_preferencias()
            montar()
        IconButton(topo,'Alternar entre gráfico e tabela',alternar,'list').pack(side='right')
        montar()

    def proximos_vencimentos(self,periodo,quantidade=5):
        """Mês sem pendências: mostra o que vem depois, em vez de uma tela vazia."""
        ano,mes=divmod(periodo.year*12+periodo.month,12)
        depois=date(ano,mes+1,1)
        itens=[]
        for p in self.banco.conexao.execute("""
                SELECT p.id,p.vencimento,p.valor,p.numero,c.descricao,c.quantidade,c.accent,c.icone
                FROM parcelas p JOIN compras c ON c.id=p.compra_id
                WHERE p.data_pagamento IS NULL AND c.cancelada=0 AND p.vencimento>=?
                ORDER BY p.vencimento,p.id LIMIT ?""",(depois.isoformat(),quantidade)):
            itens.append((p['vencimento'],'parcela',p['id'],p['descricao'],f'Parcela {p["numero"]} de {p["quantidade"]}',p['valor'],p['accent'],p['icone']))
        for r in self.assinaturas_banco.listar():
            datas=proximas(r,depois,1)
            if datas:
                itens.append((datas[0].isoformat(),'assinatura',r['id'],r['nome'],r['tipo']+' · cobrança prevista',r['valor'],r['accent'],''))
        itens.sort()
        return itens[:quantidade]

    def ajuda_visao_geral(self):
        self.informacoes('Como ler os valores',[
            ('Pago em parcelas','Soma dos pagamentos registrados no mês, pela data em que você pagou. O valor é bruto, antes de reembolsos.'),
            ('Compras feitas','Valor integral das compras feitas no mês, inclusive as parceladas. Compras canceladas ficam fora da soma.'),
            ('Falta pagar','Parcelas que vencem no mês escolhido e continuam em aberto hoje. Ao lado, à parte da soma, o que venceu em meses anteriores e as assinaturas previstas até o fim do mês.'),
            ('Total em aberto hoje','Saldo de todas as parcelas pendentes, de qualquer mês.'),
            ('Mês a mês','Cada bloco é uma compra, na cor dela. Cor cheia é o que foi pago no mês; só o contorno é o que vence nele e continua em aberto. O ponto claro sobre a coluna marca um mês que já passou com parcelas vencidas. Clique num mês para abri-lo.'),
            ('Vencimentos','Parcelas pendentes do período e cobranças previstas de assinaturas. No mês atual, entram também as parcelas vencidas de meses anteriores.')],
            'As assinaturas aparecem como previsão na agenda. Só pagamentos de parcelas entram no total pago.')

    def abrir_da_agenda(self,tipo,ident):
        self.origem_agenda=(tipo,ident)
        if tipo=='parcela':
            self.parcela(ident)
        else:
            if not hasattr(self,'tela_assinaturas'):
                self.tela_assinaturas=TelaAssinaturas(self,mostrar=False)
            self.tela_assinaturas.detalhes(ident)

    def nova_assinatura(self):
        if not hasattr(self,'tela_assinaturas'):
            self.tela_assinaturas=TelaAssinaturas(self,mostrar=False)
        self.tela_assinaturas.editar()

    def voltar_detalhe(self,tipo,ident,padrao):
        if self.origem_agenda==(tipo,ident):
            self.inicio()
            pagina=self.pagina
            def focar():
                if self.pagina is pagina and pagina.winfo_exists():
                    linhas=pagina.agenda.itens
                    linha=linhas.get((tipo,ident)) or next(iter(linhas.values()),None)
                    (linha.abrir if linha else self.nav_buttons['inicio']).focus_set()
            self.janela.after_idle(focar)
        else:
            padrao()

    def abrir_assinaturas(self):
        if hasattr(self,'tela_assinaturas'): self.tela_assinaturas.mostrar()
        else: self.tela_assinaturas=TelaAssinaturas(self)

    def recarregar_home(self):
        if self.chave_tela=='home': self.home()

    def home(self):
        if self.limpar_tela('home'): return
        r=self.geral=calcular(self.banco)
        area=None
        self.cabecalho('Compras parceladas',acao=('＋ Nova compra',self.nova_compra),info=self.sobre_compras,
            extra=('Ocultar compras quitadas' if self.mostrar_quitadas else 'Mostrar compras quitadas',
                self.alternar_quitadas,'eye' if self.mostrar_quitadas else 'eye-closed'),
            modo=('compras',lambda:self.conteudo_compras(area,r),lambda:area))
        destaque(self.page,'Saldo das parcelas em aberto',moeda(r['saldo']),
            f'{r["pendentes"]} parcelas pendentes · {moeda(r["pago"])} pagos',
            notas=[(moeda(r['valor_vencido'])+' vencidos',True)] if r['valor_vencido'] else [])
        area=Frame(self.page);area.pack(fill='x')
        self.conteudo_compras(area,r)
        # Abaixo da lista: o seletor troca só estes totais, não as compras.
        self.mensal_box=Frame(self.page);self.mensal_box.pack(fill='x',pady=(10,4))
        self.atualizar_mes()

    def conteudo_compras(self,area,r):
        """Lista ou cartões, trocados no lugar: o resto da página não se move."""
        for filho in area.winfo_children(): filho.destroy()
        registros={c['id']:c for c in self.banco.listar()}
        visiveis=[]
        for rcompra in r['compras']:
            c=registros[rcompra['id']]
            if not self.mostrar_quitadas and not c['cancelada'] and not rcompra['faltam']:continue
            visiveis.append((c,rcompra))
        self.carrossel_compras=None
        if self.modo('compras')=='cartao':
            self.lista=None
            itens=[(c['cartao_id'],dict(titulo=c['descricao'],subtitulo=rc['situacao']+' · saldo '+moeda(rc['saldo']),
                data='Próxima '+self.data(rc['proximo']) if rc['proximo'] else 'Sem parcelas pendentes',
                valor=moeda(rc['valor_proximo']) if rc['valor_proximo'] is not None else '—',
                icone=c['icone'],saldo=0 if c['cancelada'] else rc['saldo'],abrir=lambda i=c['id']:self.compra(i)))
                for c,rc in visiveis]
            def resumir(lista):
                n=len(lista)
                return dict(resumo=f'{n} compra'+('s' if n!=1 else ''),valor=moeda(sum(i['saldo'] for i in lista)),valor_rotulo='em aberto')
            self.carrossel_compras=self.carrossel(area,'compras',self.grupos_por_cartao(itens,resumir),
                self.recarregar_home,'Nenhuma compra neste cartão')
            return
        self.lista=Lista(area, compras=True, cartas=True)
        for c,rcompra in visiveis:
            proxima=rcompra['valor_proximo']
            q,n=rcompra['quitadas'],rcompra['quantidade']
            situacao_compra=rcompra['situacao'] if c['cancelada'] or not rcompra['faltam'] else f'{q} de {n} pagas'+(' · Perto de terminar' if rcompra['situacao']=='Perto de terminar' else '')
            self.lista.linha(c['id'],c['descricao'],situacao_compra,self.data(rcompra['proximo']),
                moeda(proxima) if proxima is not None else '—',c['accent'],c['icone'],
                lambda i=c['id']:self.compra(i),(lambda i=c['id']:self.pagar_proxima(i)) if proxima is not None else None,
                total_compra=moeda(c['valor_total']),saldo=moeda(rcompra['saldo']),parcelas=(q,n),
                atrasada=bool(rcompra['proximo']) and rcompra['proximo']<date.today().isoformat())
        if not registros:
            self.painel('Nenhuma compra cadastrada',area)
        elif not self.lista.itens:
            box=self.painel('Suas compras estão quitadas',area)
            Button(box,'Mostrar quitadas',self.alternar_quitadas).pack(anchor='w')

    def alternar_quitadas(self):
        self.mostrar_quitadas=not self.mostrar_quitadas
        self.preferencias['mostrar_quitadas']=self.mostrar_quitadas
        self.salvar_preferencias()
        self.home()

    def salvar_preferencias(self):
        if self.preferencias_path:
            try:self.preferencias_path.write_text(json.dumps(self.preferencias,ensure_ascii=False,indent=2),encoding='utf-8')
            except OSError as erro:self.erro('Não foi possível salvar a preferência',erro)

    # ---- modo cartão: compartilhado por compras e assinaturas ----
    def modo(self,secao):
        return 'cartao' if self.preferencias.get('modo_'+secao)=='cartao' else 'lista'

    def definir_modo(self,secao,modo,montar):
        self.preferencias['modo_'+secao]=modo
        self.salvar_preferencias()
        montar()

    def trocar_modo(self,secao,modo,montar,area):
        """Lista e cartões trocam sob uma névoa que cobre só o conteúdo, enquanto a
        pílula do seletor anda. Montar trava a tela por alguns quadros: isso acontece
        com tudo coberto e parado, e só depois o conteúdo novo entra."""
        self.concluir_troca()
        pagina=self.tela_visivel
        if self.janela.movimento_reduzido or pagina is not self.pagina or self.folha:
            self.definir_modo(secao,modo,montar);return
        self.veu.topo=max(0,area.winfo_rooty()-self.area_paginas.winfo_rooty())
        def trocar():
            self.troca_modo=None
            self.definir_modo(secao,modo,montar)
            self.janela.update_idletasks()
            self.efeito_veu=self.veu.animar(0,0.24)
        self.veu.tingir(pagina.cor)
        self.troca_modo=trocar
        self.efeito_veu=self.veu.animar(1,CURTO,trocar)

    def concluir_troca(self):
        """Uma navegação ou outro clique no meio da troca: o conteúdo pedido entra já."""
        if self.efeito_veu:
            self.efeito_veu.cancelar();self.efeito_veu=None
        if self.troca_modo:
            self.troca_modo()
            self.efeito_veu.cancelar();self.efeito_veu=None
        self.veu.definir(0)

    def alternador(self,topo,secao,montar,area):
        IconButton(topo,'Seus cartões',lambda:gerenciar_cartoes(self),'card').pack(side='right',padx=(0,8))
        AlternadorModo(topo,self.modo(secao),lambda m:self.trocar_modo(secao,m,montar,area())).pack(side='right',padx=(0,10))

    def grupos_por_cartao(self,itens,resumir):
        """itens: (cartao_id, dados da linha). Cartões cadastrados, depois os sem cartão e o de cadastro."""
        cartoes=self.banco.cartoes.listar()
        por_cartao={}
        for cartao_id,item in itens:
            por_cartao.setdefault(cartao_id,[]).append(item)
        grupos=[]
        for c in cartoes:
            lista=por_cartao.pop(c['id'],[])
            grupos.append(dict(chave=('cartao',c['id']),id=c['id'],tipo='cartao',nome=c['nome'],
                cor=CORES_CARTAO.get(c['cor']),itens=lista,**resumir(lista)))
        soltos=[i for lista in por_cartao.values() for i in lista]
        if soltos:
            grupos.append(dict(chave='sem',tipo='sem',nome='Sem cartão',cor=None,itens=soltos,**resumir(soltos)))
        grupos.append(dict(chave='novo',tipo='novo',nome='Novo cartão',itens=[]))
        return grupos

    def carrossel(self,area,secao,grupos,recarregar,vazio):
        memoria=self.__dict__.setdefault('cartao_ativo',{})
        pagina=self.pagina
        def abrir(grupo):
            formulario_cartao(self,grupo.get('id'),lambda novo:(memoria.__setitem__(secao,('cartao',novo)) if novo else None,recarregar()))
        carrossel=Carrossel(area,grupos,ativo=memoria.get(secao),
            ao_mudar=lambda chave:memoria.__setitem__(secao,chave) if chave!='novo' else None,abrir_cartao=abrir,vazio=vazio,
            pronto=lambda:self.tela_visivel is pagina and self.neblina.opacidade<.35 and self.veu.opacidade<.6)
        carrossel.pack(fill='x',pady=(4,0))
        return carrossel

    def sobre_compras(self):
        r=calcular(self.banco)
        self.informacoes('Sobre suas compras',[
            ('Total contratado',moeda(r['total'])),('Valor sem juros',moeda(r['base'])),
            ('Juros pagos (estimativa)',moeda(r['juros_pagos'])),('Descontos obtidos',moeda(r['descontos'])),('Parcelas pendentes',r['pendentes']),
            ('Parcelas quitadas',r['quitadas']),('Antecipadas',r['antecipadas']),
            ('Pago em canceladas',moeda(r['pago_canceladas'])),('Reembolsos',moeda(r['reembolsos'])),
            ('Gasto líquido em canceladas',moeda(r['pago_canceladas']-r['reembolsos']))],
            'Os totais excluem compras canceladas. Juros pagos são estimados proporcionalmente; descontos reduzem primeiro os juros. A lista segue o vencimento, com as vencidas primeiro. Perto de terminar: até três parcelas pendentes, com pelo menos metade paga.')

    def pagar_proxima(self,compra_id):
        p=self.proxima_pendente(compra_id)
        if p is None: self.recarregar()
        else: self.formulario_pagamento(p['id'])

    def proxima_pendente(self,compra_id):
        pendentes=[p for p in self.banco.parcelas(compra_id) if not p['data_pagamento']]
        return min(pendentes,key=lambda p:(p['vencimento'],p['numero']),default=None)

    def recarregar(self):
        """Refaz a página em que a pessoa está, no mesmo lugar da rolagem."""
        rota=self.chave_tela
        if isinstance(rota,tuple):
            tipo,ident=rota
            {'compra':self.compra,'parcela':self.parcela}.get(tipo,lambda i:self.tela_assinaturas.detalhes(i))(ident)
        else:
            {'home':self.home,'assinaturas':self.abrir_assinaturas}.get(rota,self.inicio)()

    def avisar(self,mensagem,acao=None):
        self.fechar_aviso()
        self.aviso=AvisoRapido(self.janela,mensagem,BG if isinstance(self.folha,Folha) else self.pagina.cor,acao)

    def fechar_aviso(self):
        aviso,self.aviso=getattr(self,'aviso',None),None
        if aviso is not None and aviso.winfo_exists(): aviso.destroy()

    def copia_de_seguranca(self,motivo='antes-pagamento'):
        caminho=self.banco.conexao.execute('PRAGMA database_list').fetchone()[2]
        if caminho:
            pasta=Path(caminho).parent/'backups';pasta.mkdir(exist_ok=True)
            with closing(sqlite3.connect(pasta/f'{motivo}-{time.time_ns()}.sqlite3')) as copia:
                self.banco.conexao.backup(copia)

    def atualizar_mes(self):
        r=self.resumo_mes=mensal(self.banco,self.mes.year,self.mes.month)
        if (getattr(self,'mes_widgets',None) and self.mes_widgets[0].winfo_exists()
                and self.mes_widgets[0].master.master == self.mensal_box):
            self.revelar_texto(self.mes_widgets,(f'Totais de {MESES[self.mes.month-1].lower()} {self.mes.year}',
                f'Previsto {moeda(r["total"])}     ·     Pago {moeda(r["pago"])}     ·     Falta {moeda(r["saldo"])}'))
            return
        self.mensal_box.columnconfigure(0,weight=1)
        row=Frame(self.mensal_box);row.grid(row=0,column=0,sticky='w')
        IconButton(row,'Mês anterior',lambda:self.trocar_mes(-1),'back').pack(side='left')
        titulo=texto(row,f'Totais de {MESES[self.mes.month-1].lower()} {self.mes.year}',size=16,bold=True,anchor='center',width=24);titulo.pack(side='left',padx=12)
        IconButton(row,'Próximo mês',lambda:self.trocar_mes(1),'next').pack(side='left')
        valores=texto(self.mensal_box,f'Previsto {moeda(r["total"])}     ·     Pago {moeda(r["pago"])}     ·     Falta {moeda(r["saldo"])}',size=12,anchor='center');valores.grid(row=1,column=0,columnspan=2,sticky='w',padx=8,pady=(0,8))
        acoes=Frame(self.mensal_box);acoes.grid(row=0,column=1,sticky='e')
        IconButton(acoes,'Mês atual',self.mes_atual,'calendar').pack(side='left',padx=3)
        IconButton(acoes,'Sobre este mês',self.sobre_mes,'info').pack(side='left',padx=3)
        self.mes_widgets=(titulo,valores)

    def revelar_texto(self,rotulos,textos):
        """Troca de mês: o texto atual se apaga no fundo, o novo acende no lugar.

        Se o mês muda de novo no meio, a saída parte da cor atual, sem piscar.
        """
        titulo=rotulos[0]
        if not hasattr(titulo,'movimento'):
            titulo.movimento=Animacao(titulo)
        def cor_atual():
            return str(titulo.cget('foreground'))
        def pintar(cor):
            for rotulo in rotulos:
                if rotulo.winfo_exists(): rotulo.configure(foreground=cor)
        def trocar():
            for rotulo,valor in zip(rotulos,textos):
                if rotulo.winfo_exists(): rotulo.configure(text=valor)
        if reduzido(titulo):
            trocar();pintar(TEXT);return
        origem=cor_atual() if cor_atual().startswith('#') else TEXT
        def acender():
            trocar()
            titulo.movimento.iniciar(lambda t:pintar(misturar_cor(BG,TEXT,t)),0.26,curva=ENTRADA)
        titulo.movimento.iniciar(lambda t:pintar(misturar_cor(origem,BG,t)),0.10,curva=SAIDA,ao_fim=acender)

    def sobre_mes(self):
        r=self.resumo_mes
        self.informacoes(f'{MESES[self.mes.month-1]} {self.mes.year}',[
            ('Parcelas',r['quantidade']),('Descontos',moeda(r['descontos'])),
            ('Atrasos anteriores',moeda(r['atrasados_anteriores']))],
            'O resumo agrupa as parcelas pelo vencimento. Antecipações já quitadas contam no mês do vencimento original.',ancora=self.mensal_box)

    def trocar_mes(self,delta):
        year,month=divmod(self.mes.year*12+self.mes.month-1+delta,12)
        if 1<=year<=9999:
            self.mudar_mes(date(year,month+1,1))

    def mes_atual(self):
        self.mudar_mes(date.today().replace(day=1))

    def mudar_mes(self,mes):
        if mes==self.mes: return
        self.mes=mes;self.atualizar_mes()
        # As informações abertas acompanham o mês.
        aberto=getattr(self.mensal_box,'informacoes',None)
        if aberto is not None and aberto.winfo_exists(): self.sobre_mes()

    # ---- formulários dentro da janela ----
    def abrir_folha(self,titulo,ao_fechar=None,voltar=None):
        """Formulário no lugar da página, que fica guardada como estava."""
        self.concluir_troca()
        if self.folha: self.folha.cancelar()
        self.fechar_aviso()
        folha=self.folha=Folha(self,titulo,ao_fechar)
        folha.voltar_para=voltar
        # Montada por baixo da página, que continua à vista até a névoa cobrir as duas.
        if self.tela_visivel: folha.lower(self.tela_visivel)
        folha.place(x=0,y=0,relwidth=1,relheight=1)
        if self.preparando or self.tela_visivel is None:
            return folha.body  # trocar_tela a traz para a frente.
        self.cancelar_transicao()
        if self.janela.movimento_reduzido:
            self.neblina.definir(0)
            self.trazer_folha()
        elif self.neblina.opacidade>=1:
            self.transicao_job=self.janela.after(1,self.revelar_folha)
        else:
            self.neblina.tingir(BG)
            self.enevoar(1,0.09,self.revelar_folha)
        return folha.body

    def trazer_folha(self):
        self.folha.lift()
        # Fora da tela, a página também sai da ordem do Tab.
        self.tela_visivel.place_forget()
        self.tingir_menu(BG)

    def revelar_folha(self):
        self.transicao_job=None
        folha=self.folha
        if not isinstance(folha,Folha): return
        self.neblina.tingir(BG)
        self.trazer_folha()
        self.janela.update_idletasks()
        if folha is not self.folha or not folha.winfo_exists(): return
        def quadro(t):
            if folha.winfo_exists(): folha.deslizar(round(56*(1-MOLA_FIRME(t))))
        self.enevoar(0,0.30,quadro_extra=quadro)

    def abrir_faixa(self,titulo,subtitulo='',nota=''):
        """Ação curta no pé da página, sem cobrir a lista."""
        self.concluir_troca()
        if self.folha: self.folha.cancelar()
        self.fechar_aviso()
        self.folha=Faixa(self,titulo,subtitulo,nota)
        return self.folha.body

    def reservar_pe(self,altura):
        """A página encolhe para a última linha não ficar presa atrás da faixa."""
        if self.tela_visivel and self.tela_visivel.winfo_manager():
            self.tela_visivel.place_configure(relheight=1,height=-altura)

    def folha_fechada(self,folha):
        if self.folha is folha: self.folha=None
        pagina=self.tela_visivel
        if pagina is None: return
        if isinstance(folha,Faixa):
            self.reservar_pe(0);return
        pagina.place(x=0,y=0,relwidth=1,relheight=1)
        if self.preparando: return
        self.cancelar_transicao()
        # Um deslize interrompido pela folha não deixa a página fora do lugar.
        pagina.canvas.coords(pagina.item,0,0)
        self.tingir_menu(pagina.cor)
        if self.janela.movimento_reduzido:
            self.neblina.definir(0);return
        self.neblina.tingir(pagina.cor)
        self.neblina.definir(1)
        self.enevoar(0,0.22)

    def fechar_folha(self):
        if self.folha: self.folha.fechar()

    def sair_da_folha(self):
        """Voltar, X ou Esc: descarta (ou guarda o rascunho) e mostra de onde a pessoa veio."""
        folha=self.folha
        if not folha: return
        folha.cancelar()
        if folha.voltar_para: folha.voltar_para()
        elif isinstance(folha,Folha): self.recarregar()

    def edicao_descartada(self,retomar):
        """Sair de uma edição não pergunta nada: avisa e deixa voltar com o que foi digitado."""
        self.janela.after_idle(lambda:self.avisar('Alterações não salvas',('Retomar',retomar)))

    def erro(self,titulo,erro):
        if self.folha: self.folha.mostrar_erro(str(erro))
        else: self.avisar(str(erro))

    def cor_nova(self):
        return sugerir(r['accent'] for r in (*self.banco.listar(),*self.assinaturas_banco.listar()))

    def nova_compra(self):
        self.formulario_compra()

    def formulario_compra(self,identificador=None,digitado=None):
        c=next((c for c in self.banco.listar() if c['id']==identificador),None)
        self.editando_compra=identificador
        def rascunho():
            if identificador is None:
                self.rascunho={k:e.get() for k,e in self.campos.items()}
                # A data sugerida não é escolha: ao reabrir, volta a ser sugerida.
                if not self.vencimento_escolhido: self.rascunho['primeiro_vencimento']=''
                return
            atual={k:e.get() for k,e in self.campos.items()}
            if atual!=original: self.edicao_descartada(lambda:self.formulario_compra(identificador,atual))
        form=self.abrir_folha('Editar compra' if c else 'Nova compra',rascunho)
        valores=dict(descricao=c['descricao'],data_compra=self.data(c['data_compra']),valor_base=valor_editavel(c['valor_base']),valor_total=valor_editavel(c['valor_total']),quantidade=str(c['quantidade']),primeiro_vencimento=self.data(c['primeiro_vencimento']),accent=c['accent']) if c else self.rascunho
        valores={**valores,'icone':c['icone'] if c else valores.get('icone',''),
            'cartao':c['cartao_id'] if c else valores.get('cartao','')}
        if c and digitado: valores=digitado
        self.vencimento_escolhido=bool(valores.get('primeiro_vencimento'))
        if not self.vencimento_escolhido:
            valores={**valores,'primeiro_vencimento':date.today().strftime('%d/%m/%Y')}
        grid=Frame(form);grid.pack(fill='x')
        grid.columnconfigure(0,minsize=210)
        grid.columnconfigure(1,weight=1)
        self.campos={}
        specs=[('descricao','Descrição'),('data_compra','Data da compra'),('valor_base','Valor sem juros (R$)'),('valor_total','Valor com juros (R$)'),('quantidade','Parcelas'),('cartao','Cartão (opcional)'),('primeiro_vencimento','Primeiro vencimento')]
        for i,(key,title) in enumerate(specs):
            texto(grid,title,size=12,bold=True).grid(row=i,column=0,sticky='nw',padx=(0,20),pady=(21,10))
            area=Frame(grid);area.grid(row=i,column=1,sticky='ew',pady=10)
            if key in ('data_compra','primeiro_vencimento'):
                campo=SeletorData(area,valores[key],estilo='Pill.TCombobox')
                campo.pack(fill='x')
            elif key=='cartao':
                campo=CampoCartao(area,self.banco.cartoes.listar(),valores.get('cartao'))
                campo.pack(fill='x')
            else:
                campo=ttk.Entry(area,justify='center',style='Pill.TEntry',width=8 if key=='quantidade' else 22)
                campo.insert(0,valores[key])
                if key=='quantidade': campo.pack(anchor='w',ipadx=8)
                else: campo.pack(fill='x')
            self.campos[key]=campo
        self.nota_vencimento=texto(area,'',size=9,muted=True,wraplength=300,justify='center')
        self.vencimento_do_cartao(ajustar=c is None)
        for campo in (self.campos['data_compra'],self.campos['primeiro_vencimento']):
            for seletor in (campo.dia,campo.mes,campo.ano):
                seletor.bind('<<ComboboxSelected>>',lambda e,escolha=campo is self.campos['primeiro_vencimento']:self.vencimento_do_cartao(escolha),add='+')
        self.campos['cartao'].combo.bind('<<ComboboxSelected>>',lambda e:self.vencimento_do_cartao(),add='+')
        texto(grid,'Ícone',size=12,bold=True).grid(row=7,column=0,sticky='nw',padx=(0,20),pady=(22,10))
        self.campos['icone']=CampoIcone(grid,valores['icone'])
        self.campos['icone'].grid(row=7,column=1,sticky='ew',pady=10)
        self.ajuda_formulario('Sem juros? Deixe o total com juros vazio.\nOs valores usam o formato 1.500,50.\nParcelas pagas são preservadas; alterações de valores ou prazo recalculam as pendentes.\nEscolha um ícone da biblioteca Phosphor. A coleção está disponível sem internet.')
        texto(grid,'Cor',size=12,bold=True).grid(row=8,column=0,sticky='w',padx=(0,20),pady=10)
        self.campos['accent']=CampoCor(grid,valores.get('accent') or self.cor_nova())
        self.campos['accent'].grid(row=8,column=1,sticky='ew',pady=10)
        self.campos['icone'].bind('<<Abriu>>',lambda e:self.janela.after_idle(self.mostrar_no_rolo,self.campos['icone']))
        self.campos['accent'].ao_mudar(self.campos['icone'].pintar)
        if c: texto(form,'Alterar valores ou prazo recalcula apenas as parcelas pendentes.',muted=True,wraplength=680,justify='center').pack(anchor='center',pady=10)
        Button(self.folha.footer,'Salvar compra' if c else 'Cadastrar compra',self.salvar,icon='check',primary=True).pack(anchor='center')
        original={k:e.get() for k,e in self.campos.items()} if not digitado else None
        self.campos['descricao'].focus_set()

    def vencimento_do_cartao(self,escolha=False,ajustar=True):
        """O dia vem do cartão; a pessoa escolhe só o mês da primeira parcela."""
        self.vencimento_escolhido|=escolha
        campo=self.campos['primeiro_vencimento']
        cartao=next((k for k in self.banco.cartoes.listar() if str(k['id'])==self.campos['cartao'].get()),None)
        dia=cartao and cartao['vencimento']
        campo.dia.configure(state='disabled' if dia else 'readonly',style='Fixo.Pill.TCombobox' if dia else 'Pill.TCombobox')
        if not dia:
            self.nota_vencimento.pack_forget();return
        self.nota_vencimento.configure(text=f'{cartao["nome"]} {vence_no_dia(cartao)}. Escolha só o mês da primeira parcela.')
        self.nota_vencimento.pack(anchor='center',pady=(4,0))
        # Com a primeira parcela paga, a data dela é histórico: não se mexe aqui.
        paga=self.editando_compra is not None and any(p['numero']==1 and p['data_pagamento'] for p in self.banco.parcelas(self.editando_compra))
        if paga or not ajustar: return
        try:
            compra=ler_data(self.campos['data_compra'].get())
            primeiro=primeira_fatura(compra,ler_data(campo.get()),dia) if self.vencimento_escolhido else fatura_sugerida(compra,dia)
        except ValueError: return
        campo.insert(0,primeiro.strftime('%d/%m/%Y'))

    def salvar(self):
        try: self.banco.salvar({k:e.get() for k,e in self.campos.items()},self.editando_compra)
        except (ValueError,sqlite3.Error) as erro:
            self.erro('Confira a compra',erro);return
        i=self.editando_compra
        if i is None: self.rascunho=self.padrao()
        self.fechar_folha()
        self.compra(i) if i is not None else self.home()

    def compra(self,identificador):
        c=next(c for c in self.banco.listar() if c['id']==identificador)
        if self.limpar_tela(('compra',identificador),viva(c['accent'])): return
        self.compra_id=identificador
        r=next(c for c in calcular(self.banco)['compras'] if c['id']==identificador)
        self.cabecalho('',voltar=self.home,
            acao=None if c['cancelada'] else ('Editar compra',lambda:self.formulario_compra(identificador)),
            info=lambda:self.sobre_compra(identificador))
        atraso='' if not r['vencidas'] else '1 vencida' if r['vencidas']==1 else f'{r["vencidas"]} vencidas'
        Abre(self.page,c['descricao'],'Saldo restante',moeda(r['saldo']),f'{r["quitadas"]} de {r["quantidade"]} pagas'+(' · '+(atraso or r['situacao']) if atraso or r['situacao']!='Em andamento' else ''),icone=c['icone'],
            parcelas=(r['quitadas'],r['quantidade']))
        p=None if c['cancelada'] else self.proxima_pendente(identificador)
        self.proxima=p and proxima_parcela(self.page,f'Parcela {p["numero"]} de {r["quantidade"]}',
            quando(p['vencimento']) if r['vencidas'] else ' · '.join(filter(None,('Vence '+self.data(p['vencimento']),quando(p['vencimento']).lower()))),
            moeda(p['valor']),bool(r['vencidas']),lambda:self.formulario_pagamento(p['id']),lambda:self.parcela(p['id']))
        detalhes_em_lista(self.page,[('Valor pago',moeda(r['pago'])),('Juros pagos',moeda(r['juros_pagos'])),
            ('Cartão',cartao_e_dia(self.banco.cartoes.listar(),c['cartao_id']))])
        box=self.painel()
        texto(box,'Parcelas',size=17,bold=True).pack(anchor='w',pady=(8,4))
        self.lista_parcelas=TabelaParcelas(box,self.banco.parcelas(identificador),c['cancelada'],self.parcela,pagar=self.formulario_pagamento)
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
        dados.append(('Cartão',cartao_e_dia(self.banco.cartoes.listar(),c['cartao_id'])))
        if c['cancelada']: dados.append(('Reembolso registrado',moeda(c['reembolso'])))
        self.informacoes('Sobre a compra',dados,
            'Os juros pagos são uma estimativa proporcional. Descontos reduzem primeiro os juros da parcela.')

    def formulario_cancelamento(self):
        c=next(c for c in self.banco.listar() if c['id']==self.compra_id)
        pago=sum(p['valor_pago'] or 0 for p in self.banco.parcelas(self.compra_id))
        form=self.abrir_faixa('Atualizar reembolso' if c['cancelada'] else 'Cancelar compra',
            f'{c["descricao"]} · {moeda(pago)} pagos até aqui',
            'A compra está cancelada e continua no histórico.' if c['cancelada'] else
            'A compra fica no histórico, sem cobranças pendentes. Não dá para reativar depois.')
        self.reembolso_status=choice_field(form,'Recebeu reembolso?',['Não','Sim'],'Sim' if c['reembolso'] else 'Não',0,0)
        self.reembolso_valor=field(form,'Valor reembolsado (R$)',valor_editavel(c['reembolso']),0,1)
        Button(self.folha.footer,'Salvar reembolso' if c['cancelada'] else 'Cancelar compra',self.cancelar_compra,icon='check',primary=True).pack(side='right')

    def cancelar_compra(self):
        valor=self.reembolso_valor.get() if self.reembolso_status.get()=='Sim' else '0'
        try:
            if self.reembolso_status.get()=='Sim': dinheiro(valor)
            self.banco.cancelar(self.compra_id,valor)
        except (ValueError,sqlite3.Error) as erro:
            self.erro('Confira o cancelamento',erro);return
        self.fechar_folha();self.compra(self.compra_id)

    def parcela(self,identificador):
        p=self.banco.parcela(identificador)
        c=next(c for c in self.banco.listar() if c['id']==p['compra_id'])
        if self.limpar_tela(('parcela',identificador),viva(c['accent'])): return
        self.parcela_id=identificador;self.compra_id=p['compra_id']
        self.cabecalho('',voltar=lambda:self.voltar_detalhe('parcela',identificador,lambda:self.compra(p['compra_id'])),info=lambda:self.sobre_parcela(identificador))
        estado='Cancelada' if c['cancelada'] and not p['data_pagamento'] else situacao(p)
        Abre(self.page,f'Parcela {p["numero"]} de {c["quantidade"]}',c['descricao'],moeda(p['valor']),estado+' · Vencimento '+self.data(p['vencimento']),icone=c['icone'])
        if p['data_pagamento']:
            detalhes_em_lista(self.page,[('Valor pago',moeda(p['valor_pago'])),('Data de pagamento',self.data(p['data_pagamento'])),('Desconto',moeda(p['valor']-p['valor_pago']))])
        if c['cancelada']:
            texto(self.page,'Compra cancelada',muted=True).pack(anchor='center',pady=18);return
        box=Frame(self.page);box.pack(anchor='center',pady=14)
        if p['data_pagamento']:
            Button(box,'Desfazer pagamento',self.desfazer).pack(anchor='center')
        else:
            Button(box,'Registrar pagamento',self.formulario_pagamento,primary=True).pack(side='left',padx=5)
            if not p['dia_cartao']:
                IconButton(box,'Alterar vencimento',self.formulario_vencimento,'calendar').pack(side='left',padx=5)
        if p['dia_cartao'] and not p['data_pagamento']:
            texto(self.page,f'O dia {p["dia_cartao"]} vem do cartão {p["cartao"]}.',muted=True).pack(anchor='center',pady=(0,12))

    def sobre_parcela(self,identificador):
        p=self.banco.parcela(identificador)
        self.informacoes('Sobre a parcela',[
            ('Parcela',p['numero']),('Vencimento',self.data(p['vencimento'])),
            ('Pagamento',self.data(p['data_pagamento'])),('Valor previsto',moeda(p['valor'])),
            ('Valor pago',moeda(p['valor_pago'] or 0)),
            ('Desconto',moeda(p['valor']-p['valor_pago'] if p['data_pagamento'] else 0))],
            'Pagamento antes do vencimento é antecipação. Para corrigir um pagamento, desfaça o registro e informe os dados novamente.')

    def formulario_pagamento(self,identificador=None):
        """O mesmo formulário em qualquer tela, sem sair dela: hoje e o valor cheio já preenchidos."""
        if identificador is not None: self.parcela_id=identificador
        p=self.banco.parcela(self.parcela_id)
        c=next(c for c in self.banco.listar() if c['id']==p['compra_id'])
        form=self.abrir_faixa('Registrar pagamento',c['descricao']+' · '+' · '.join(filter(None,(
            f'Parcela {p["numero"]} de {c["quantidade"]}','vencimento '+self.data(p['vencimento']),
            '' if p['data_pagamento'] else quando(p['vencimento']).lower()))),self.SEM_DESCONTO)
        self.pagamento_data=date_field(form,'Data do pagamento',date.today().strftime('%d/%m/%Y'),0,0)
        self.pagamento_valor=field(form,'Valor (R$)',valor_editavel(p['valor']),0,1,width=14)
        form.columnconfigure(1,uniform='')  # A data pede mais espaço que o valor.
        form.columnconfigure(0,uniform='')
        nota=self.folha.nota
        def conferir(event=None):
            """O desconto aparece enquanto se digita, no lugar de uma pergunta depois."""
            try: desconto=p['valor']-self.ler_valor_pago()
            except ValueError: desconto=0
            nota.configure(text=f'Quita a parcela com desconto de {moeda(desconto)}.' if desconto>0 else self.SEM_DESCONTO)
        self.pagamento_valor.bind('<KeyRelease>',conferir)
        Button(self.folha.footer,'Registrar',self.pagar,primary=True).pack(side='right')
        self.folha.ao_confirmar(self.pagar)
        self.pagamento_valor.focus_set()

    SEM_DESCONTO='Um valor menor quita a parcela com desconto.'

    def ler_valor_pago(self):
        valor=self.pagamento_valor.get().strip()
        return 0 if valor in ('0','0,0','0,00') else dinheiro(valor)

    def pagar(self):
        p=self.banco.parcela(self.parcela_id)
        texto_valor=self.pagamento_valor.get().strip()
        try:
            valor=self.ler_valor_pago()
            data=ler_data(self.pagamento_data.get())
            if data>date.today() or data.isoformat()<p['data_compra']: raise ValueError('O pagamento deve ocorrer entre a data da compra e hoje.')
            if valor>p['valor']: raise ValueError('Informe o valor previsto ou menor, com desconto.')
            self.copia_de_seguranca()
            self.banco.pagar(p['id'],self.pagamento_data.get(),texto_valor)
        except (ValueError,sqlite3.Error,OSError) as erro:
            self.erro('Confira o pagamento',erro);return
        self.fechar_folha();self.recarregar()
        nome=next(c['descricao'] for c in self.banco.listar() if c['id']==p['compra_id'])
        desconto=f' com desconto de {moeda(p["valor"]-valor)}' if valor<p['valor'] else ''
        self.avisar(f'Parcela {p["numero"]} paga{desconto} · {nome}',('Desfazer',lambda:self.reverter(p['id'])))

    def reverter(self,identificador):
        """Desfaz pelo aviso o pagamento recém-registrado, sem nova confirmação."""
        try: self.banco.desfazer(identificador)
        except (ValueError,sqlite3.Error) as erro:
            self.erro('Pagamento',erro);return
        self.recarregar()
        self.avisar('Pagamento desfeito')

    def desfazer(self):
        paga=self.banco.parcela(self.parcela_id)
        try: self.banco.desfazer(paga['id'])
        except (ValueError,sqlite3.Error) as erro:
            self.erro('Pagamento',erro);return
        self.recarregar()
        def refazer():
            try: self.banco.refazer(paga)
            except (ValueError,sqlite3.Error) as erro:
                self.erro('Pagamento',erro);return
            self.recarregar()
        self.avisar('Pagamento desfeito',('Refazer',refazer))

    def formulario_vencimento(self):
        p=self.banco.parcela(self.parcela_id)
        form=self.abrir_faixa('Alterar vencimento',f'Parcela {p["numero"]} · vence em {self.data(p["vencimento"])}','Só esta parcela muda.')
        self.vencimento_campo=date_field(form,'Novo vencimento',self.data(p['vencimento']))
        Button(self.folha.footer,'Salvar vencimento',self.vencimento,primary=True).pack(side='right')
        self.folha.ao_confirmar(self.vencimento)

    def vencimento(self):
        try: self.banco.vencimento(self.parcela_id,self.vencimento_campo.get())
        except (ValueError,sqlite3.Error) as erro:
            self.erro('Confira o vencimento',erro);return
        self.fechar_folha();self.parcela(self.parcela_id)

    def fechar(self):
        self.cancelar_transicao()
        self.banco.fechar();self.janela.destroy()


if __name__=='__main__':
    root=tk.Tk()
    try:
        banco=Banco(Path(os.environ.get('FINANCAS_DADOS', PASTA/'dados'))/'compras.sqlite3')
        Aplicativo(root,banco,abertura=os.environ.get('FINANCAS_SEM_ABERTURA')!='1')
    except sqlite3.Error as erro:
        messagebox.showerror('Erro ao abrir os dados',str(erro),parent=root)
        root.destroy()
    else: root.mainloop()

