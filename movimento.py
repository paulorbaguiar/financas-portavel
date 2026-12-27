"""Motor de movimento do app: um relógio por janela, curvas, molas e coreografias.

Tudo que se move passa por aqui, para que cada efeito siga a mesma física:

* ``Relogio``: um único ``after`` por janela avança todos os efeitos no mesmo
  quadro (até 144 Hz). Parado, não agenda nada. O tempo
  dele não corre durante uma travada: o movimento continua de onde estava.
* Curvas cúbicas de Bézier (as mesmas do CSS) e uma mola analítica.
* ``Mola``: física de verdade (massa, rigidez, atrito). Pode ser redirecionada
  no meio do caminho mantendo a velocidade, sem "pulos" quando o mouse sai e
  volta antes do fim.
* ``tween``: interpola de 0 a 1 com atraso, curva e callback ao terminar.
* ``Palco``: segura entradas de páginas montadas por baixo da atual e as dispara
  em cascata quando a página aparece.

Com "Reduzir movimento" ativo no macOS, tudo pula direto para o estado final.
"""
import sys
import time
import tkinter as tk

# Durações em segundos: um vocabulário pequeno mantém o app coerente.
MICRO = 0.09
CURTO = 0.16
MEDIO = 0.28
LONGO = 0.42
ENFASE = 0.62

QUADRO = 1/144  # O monitor mais rápido em uso; o Tk entrega o que conseguir e o tempo decorrido corrige.
SALTO = 0.034  # O máximo que o movimento avança de um quadro para o outro.


# ---------------------------------------------------------------- curvas
def bezier(x1, y1, x2, y2):
    """Curva cúbica de Bézier como no CSS (cubic-bezier)."""
    cx = 3 * x1
    bx = 3 * (x2 - x1) - cx
    ax = 1 - cx - bx
    cy = 3 * y1
    by = 3 * (y2 - y1) - cy
    ay = 1 - cy - by

    def x_de(s):
        return ((ax * s + bx) * s + cx) * s

    def dx_de(s):
        return (3 * ax * s + 2 * bx) * s + cx

    def curva(t):
        if t <= 0:
            return 0.0
        if t >= 1:
            return 1.0
        s = t
        for _ in range(8):  # Newton-Raphson; converge em poucas iterações.
            erro = x_de(s) - t
            if abs(erro) < 1e-6:
                break
            d = dx_de(s)
            if abs(d) < 1e-6:
                break
            s -= erro / d
        else:
            # Bisseção de segurança para curvas muito íngremes.
            baixo, alto = 0.0, 1.0
            s = t
            for _ in range(20):
                if x_de(s) < t:
                    baixo = s
                else:
                    alto = s
                s = (baixo + alto) / 2
        return ((ay * s + by) * s + cy) * s
    return curva


PADRAO = bezier(.2, 0, 0, 1)        # entra rápido e assenta devagar
ENTRADA = bezier(.05, .7, .1, 1)    # para elementos que chegam
SAIDA = bezier(.3, 0, .8, .15)      # para elementos que vão embora
SUAVE = bezier(.4, 0, .2, 1)        # movimento de um ponto a outro


def cubica(t):
    return 1 - (1 - t) ** 3


def quartica(t):
    return 1 - (1 - t) ** 4


def recuo(t, folga=1.70158):
    """Passa do destino e volta (ease-out-back)."""
    t -= 1
    return 1 + (folga + 1) * t ** 3 + folga * t ** 2


def mola(amortecimento=0.55, oscilacoes=1.6):
    """Mola subamortecida normalizada: começa em 0, termina exatamente em 1."""
    import math
    omega = 2 * math.pi * oscilacoes
    zeta = max(0.05, min(0.99, amortecimento))
    wd = omega * math.sqrt(1 - zeta * zeta)

    def bruto(t):
        envelope = math.exp(-zeta * omega * t)
        return 1 - envelope * (math.cos(wd * t) + zeta * omega / wd * math.sin(wd * t))
    residuo = 1 - bruto(1.0)

    def curva(t):
        if t <= 0:
            return 0.0
        if t >= 1:
            return 1.0
        # Distribui o resíduo no fim para pousar exatamente em 1, sem salto.
        return bruto(t) + residuo * t ** 3
    return curva


MOLA = mola()
MOLA_FIRME = mola(.72, 1.2)


# ------------------------------------------------------------------ cores
def rgb(cor):
    return tuple(int(cor[i:i + 2], 16) for i in (1, 3, 5))


def hexa(canais):
    return '#' + ''.join(f'{max(0, min(255, round(c))):02x}' for c in canais)


def misturar(origem, destino, t):
    a, b = rgb(origem), rgb(destino)
    return hexa(x + (y - x) * t for x, y in zip(a, b))


def interpolar(a, b, t):
    return a + (b - a) * t


# ---------------------------------------------------------------- relógio
def existe(widget):
    """Pergunta ao Tk diretamente (janelas em saída animada sobrescrevem winfo_exists)."""
    try:
        return bool(int(widget.tk.call('winfo', 'exists', widget._w)))
    except (tk.TclError, AttributeError):
        return False


def na_janela(widget):
    """O widget está na parte da página que a janela mostra? O que está abaixo da dobra
    nasce pronto: animar o que ninguém vê só rouba quadros do que está à vista."""
    try:
        janela = widget.winfo_toplevel()
        topo, alto = janela.winfo_rooty(), janela.winfo_height()
        y = widget.winfo_rooty()
        return alto <= 1 or topo - widget.winfo_height() <= y <= topo + alto
    except tk.TclError:
        return False


def reduzido(widget):
    try:
        return bool(getattr(widget._root(), 'movimento_reduzido', False))
    except (AttributeError, tk.TclError):
        return False


class Relogio:
    """Batida única por janela: todos os efeitos ativos avançam no mesmo quadro."""

    def __init__(self, root):
        self.root = root
        self.tarefas = {}
        self.sequencia = 0
        self.job = None
        self.batendo = False
        self.proximo = 0.0
        self.agora = self.real = time.perf_counter()
        root.bind('<Destroy>', self._destruir, add='+')

    def _destruir(self, event):
        if event.widget is self.root:
            self.tarefas.clear()
            if self.job is not None:
                try:
                    self.root.after_cancel(self.job)
                except tk.TclError:
                    pass
                self.job = None

    def adicionar(self, passo):
        """passo(agora) -> True enquanto ainda houver movimento."""
        self.sequencia += 1
        self.tarefas[self.sequencia] = passo
        # No meio de uma batida, quem agenda a próxima é ela mesma. Agendar aqui
        # também abria um segundo relógio, e uma lista inteira entrando abria dezenas:
        # juntos, não deixavam o Tk pintar a tela até a animação acabar.
        if self.job is None and not self.batendo:
            self.real = time.perf_counter()
            self.proximo = self.real + QUADRO
            self._agendar()
        return self.sequencia

    def _agendar(self):
        # Ao menos 1 ms livre entre dois quadros: é nele que o Tk pinta.
        espera = max(1, round((self.proximo - time.perf_counter()) * 1000))
        try:
            self.job = self.root.after(espera, self._bater)
        except tk.TclError:
            self.tarefas.clear()

    def remover(self, chave):
        self.tarefas.pop(chave, None)

    def ativa(self, chave):
        return chave in self.tarefas

    def _bater(self):
        self.job = None
        self.batendo = True
        inicio = time.perf_counter()
        # Montar uma tela pode segurar o Tk por dezenas de quadros. Descontar esse tempo
        # do movimento faria tudo saltar para perto do fim.
        self.agora += min(SALTO, max(0.0, inicio - self.real))
        self.real = inicio
        for chave, passo in list(self.tarefas.items()):
            if chave not in self.tarefas:
                continue
            try:
                continuar = passo(self.agora)
            except tk.TclError:
                continuar = False
            except Exception:  # um efeito quebrado não pode parar os outros
                continuar = False
                try:
                    self.root.report_callback_exception(*sys.exc_info())
                except tk.TclError:
                    pass
            if not continuar:
                self.tarefas.pop(chave, None)
        self.batendo = False
        if self.tarefas:
            # Conta a partir do horário previsto, não do fim do desenho: o ritmo fica
            # constante mesmo com quadros de custos diferentes.
            self.proximo = max(self.proximo + QUADRO, inicio)
            self._agendar()


def relogio(widget):
    root = widget._root()
    atual = root.__dict__.get('_relogio')
    if atual is None:
        atual = root._relogio = Relogio(root)
    return atual


class Efeito:
    """Alça de um tween: cancelar() interrompe; ativo diz se ainda anda."""

    def __init__(self, widget, chave):
        self.widget = widget
        self.chave = chave

    @property
    def ativo(self):
        return self.chave is not None and relogio(self.widget).ativa(self.chave)

    def cancelar(self):
        if self.chave is not None:
            try:
                relogio(self.widget).remover(self.chave)
            except (tk.TclError, AttributeError):
                pass
            self.chave = None


def tween(widget, duracao, aplicar, curva=PADRAO, atraso=0.0, ao_fim=None, imediato=True):
    """Chama aplicar(valor) de 0 até 1 seguindo a curva; ao_fim() ao terminar.

    O progresso vem do tempo do relógio: quadros atrasados não esticam o efeito,
    e uma travada longa não o faz saltar.
    """
    if reduzido(widget) or duracao <= 0:
        aplicar(1.0)
        if ao_fim:
            ao_fim()
        return Efeito(widget, None)
    inicio = relogio(widget).agora + atraso
    if imediato and atraso <= 0:
        aplicar(curva(0.0))

    def passo(agora):
        if not existe(widget):
            return False
        if agora < inicio:
            return True
        t = min(1.0, (agora - inicio) / duracao)
        aplicar(curva(t) if t < 1 else 1.0)
        if t >= 1:
            if ao_fim:
                ao_fim()
            return False
        return True
    return Efeito(widget, relogio(widget).adicionar(passo))


class Mola:
    """Valor com física de mola; ir(alvo) muda o destino preservando a velocidade.

    rigidez e atrito seguem o modelo massa-mola (massa 1). Valores típicos:
    rigidez 380/atrito 22 é firme; 260/14 balança um pouco.
    """

    def __init__(self, widget, valor, aplicar, rigidez=380.0, atrito=24.0, precisao=0.001):
        self.widget = widget
        self.valor = float(valor)
        self.alvo = float(valor)
        self.velocidade = 0.0
        self.aplicar = aplicar
        self.rigidez = rigidez
        self.atrito = atrito
        self.precisao = precisao
        self.chave = None
        self.ultimo = None

    @property
    def ativa(self):
        return self.chave is not None and relogio(self.widget).ativa(self.chave)

    def ir(self, alvo, rigidez=None, atrito=None, impulso=0.0):
        self.alvo = float(alvo)
        if rigidez is not None:
            self.rigidez = rigidez
        if atrito is not None:
            self.atrito = atrito
        self.velocidade += impulso
        if reduzido(self.widget):
            self.parar(self.alvo)
            return
        if not self.ativa:
            self.ultimo = relogio(self.widget).agora
            self.chave = relogio(self.widget).adicionar(self._passo)

    def parar(self, valor=None):
        if self.chave is not None:
            relogio(self.widget).remover(self.chave)
            self.chave = None
        if valor is not None:
            self.valor = self.alvo = float(valor)
            self.velocidade = 0.0
            self.aplicar(self.valor)

    def _passo(self, agora):
        if not existe(self.widget):
            self.chave = None
            return False
        dt = min(0.05, max(0.0, agora - (self.ultimo or agora)))
        self.ultimo = agora
        # Subpassos fixos: estável mesmo se um quadro atrasar.
        passos = max(1, int(dt / 0.002))
        h = dt / passos
        for _ in range(passos):
            forca = -self.rigidez * (self.valor - self.alvo) - self.atrito * self.velocidade
            self.velocidade += forca * h
            self.valor += self.velocidade * h
        parado = abs(self.velocidade) < self.precisao * 10 and abs(self.valor - self.alvo) < self.precisao
        if parado:
            self.valor = self.alvo
            self.velocidade = 0.0
        self.aplicar(self.valor)
        if parado:
            self.chave = None
            return False
        return True


# ------------------------------------------------------------------ palco
class Palco:
    """Entradas de conteúdo que esperam a página ficar visível.

    Páginas novas são montadas por baixo da atual. Uma lista que nasce ali não
    pode começar a cascata antes de aparecer; ela se registra aqui e o app
    chama ``revelar(pagina)`` quando a troca termina. Fora de uma troca, a
    entrada começa no próximo ciclo ocioso.

    Cada entrada recebe ``iniciar(atraso, ordem)``: ``atraso`` em segundos (ou
    None para pular direto ao estado final) e ``ordem``, a posição dela na
    leva, para a cascata escalonar de cima para baixo.
    """

    def __init__(self, root):
        self.root = root
        self.oculta = None
        self.fila = []
        self.imediatas = []
        self.job = None

    @staticmethod
    def _vivo(widget):
        try:
            return bool(widget.winfo_exists())
        except tk.TclError:
            return False

    @staticmethod
    def _dentro_de(pagina, widget):
        prefixo = str(pagina)
        nome = str(widget)
        return nome == prefixo or nome.startswith(prefixo + '.')

    def ocultar(self, pagina):
        """Uma nova página está sendo montada por baixo. O que sobrou de outra
        página que nunca apareceu vai direto ao estado final."""
        sobras = [item for item in self.fila if self._vivo(item[0])]
        self.fila = []
        self.oculta = pagina
        for ordem, (_, iniciar) in enumerate(sobras):
            iniciar(None, ordem)

    def _oculto(self, widget):
        if self.oculta is None:
            return False
        if not self._vivo(self.oculta):
            self.oculta = None
            return False
        return self._dentro_de(self.oculta, widget)

    def entrar(self, widget, iniciar):
        if reduzido(widget):
            iniciar(None, 0)
            return
        if self._oculto(widget):
            self.fila.append((widget, iniciar))
            return
        self.imediatas.append((widget, iniciar))
        if self.job is None:
            self.job = self.root.after_idle(self._soltar)

    def _soltar(self):
        self.job = None
        levas, self.imediatas = self.imediatas, []
        ordem = 0
        for widget, iniciar in levas:
            if self._vivo(widget):
                iniciar(0.0, ordem)
                ordem += 1

    def revelar(self, pagina, atraso=0.0):
        if pagina is self.oculta:
            self.oculta = None
        restantes = []
        ordem = 0
        for widget, iniciar in self.fila:
            if not self._vivo(widget):
                continue
            if self._dentro_de(pagina, widget):
                iniciar(atraso, ordem)
                ordem += 1
            else:
                restantes.append((widget, iniciar))
        self.fila = restantes


def palco(widget):
    root = widget._root()
    atual = root.__dict__.get('_palco')
    if atual is None:
        atual = root._palco = Palco(root)
    return atual


def depois(widget, atraso, acao):
    """after() seguro: não dispara se o widget sumir antes (sem 'invalid command')."""
    return tween(widget, 0.001, lambda t: None, lambda t: t, atraso=max(0.0, atraso),
                 ao_fim=acao, imediato=False)


# --------------------------------------------------------- coreografias
def surgir_texto(widgets, atraso=0.0, duracao=0.34, curva=ENTRADA):
    """Textos nascem da cor do fundo até a própria cor (labels tk e ttk)."""
    alvos = []
    pintadas = {}
    for w in widgets:
        try:
            opcao = 'foreground' if 'foreground' in w.keys() else 'fg'
            final = str(w.cget(opcao))
            fundo = w.cget('background') if 'background' in w.keys() else w.cget('bg')
            fundo = str(fundo)
            if not (final.startswith('#') and len(final) == 7 and fundo.startswith('#') and len(fundo) == 7):
                continue
            w.configure(**{opcao: fundo})
            alvos.append((w, opcao, final))
        except tk.TclError:
            continue
    if not alvos:
        return None

    def aplicar(t):
        for w, opcao, final in alvos:
            try:
                if w.winfo_exists():
                    fundo = w.cget('background') if opcao == 'foreground' else w.cget('bg')
                    cor = misturar(str(fundo), final, t) if t < 1 else final
                    if pintadas.get(w) != cor:  # No fim da curva, vários quadros têm a mesma cor.
                        pintadas[w] = cor
                        w.configure(**{opcao: cor})
            except tk.TclError:
                pass
    return tween(alvos[0][0], duracao, aplicar, curva, atraso=atraso, imediato=False)


def esperar_movimento(root, limite=3.0):
    """Para testes: processa eventos até nenhum efeito estar em andamento."""
    fim = time.perf_counter() + limite
    root.update()
    while time.perf_counter() < fim:
        rel = root.__dict__.get('_relogio')
        pal = root.__dict__.get('_palco')
        if (rel is None or not rel.tarefas) and (pal is None or (not pal.imediatas and pal.job is None)):
            root.update()
            rel = root.__dict__.get('_relogio')
            if rel is None or not rel.tarefas:
                return True
        root.update()
        time.sleep(0.004)
    return False
