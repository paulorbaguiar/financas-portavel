"""Barra nativa escura, diálogos do tema e movimentos curtos."""
import ctypes
from ctypes import wintypes
import sys
import time
import tkinter as tk
from tema import BG, SURFACE, PRIMARY, TEXT, MUTED, PINK, label, Button, Panel


def barra_escura(window):
    if sys.platform != 'win32':
        return {}
    try:
        window.update_idletasks()
        user = ctypes.windll.user32
        user.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
        user.GetAncestor.restype = wintypes.HWND
        hwnd = user.GetAncestor(window.winfo_id(), 2)
        setter = ctypes.windll.dwmapi.DwmSetWindowAttribute
        setter.argtypes = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
        setter.restype = ctypes.c_long
        def cor(hexadecimal):
            r,g,b = (int(hexadecimal[i:i+2],16) for i in (1,3,5))
            return r | g << 8 | b << 16
        results = {}
        for attribute,value in ((20,1),(35,cor(BG)),(36,cor(TEXT)),(34,cor(SURFACE))):
            v = ctypes.c_uint(value)
            results[attribute] = setter(hwnd,attribute,ctypes.byref(v),ctypes.sizeof(v))
        return results
    except (AttributeError,OSError,tk.TclError):
        return {}


class Dialogos:
    def abrir(self,title,message,parent,confirmar=False,tipo='Aviso'):
        dialog = tk.Toplevel(parent)
        dialog.withdraw()
        dialog.configure(bg=SURFACE)
        dialog.title(title)
        dialog.transient(parent)
        dialog.resizable(False,False)
        result = False
        anterior = parent.focus_get()
        grab = parent.grab_current()
        def fechar(valor=False):
            nonlocal result
            result = valor
            dialog.destroy()
        body = tk.Frame(dialog,bg=SURFACE,padx=26,pady=24)
        body.pack(fill='both',expand=True)
        label(body,'?  Confirmação' if confirmar else '●  '+tipo,color=PINK,size=11,bold=True).pack(anchor='w')
        label(body,title,size=18,bold=True,wraplength=460).pack(anchor='w',pady=(10,12))
        label(body,message,color=TEXT,wraplength=460,justify='left').pack(anchor='w')
        actions=tk.Frame(body,bg=SURFACE); actions.pack(fill='x',pady=(24,0))
        if confirmar:
            cancel=Button(actions,'Cancelar',lambda:fechar(False),width=140)
            cancel.pack(side='left',padx=(0,10))
        ok=Button(actions,'Confirmar' if confirmar else 'Entendi',lambda:fechar(True),primary=True,width=160)
        ok.pack(side='right')
        dialog.protocol('WM_DELETE_WINDOW',fechar)
        dialog.bind('<Escape>',lambda e:fechar(False))
        # Button handles Enter/Space on focused action; destructive confirmation defaults to Cancel.
        dialog.update_idletasks()
        width=max(480,dialog.winfo_reqwidth()); height=dialog.winfo_reqheight()
        x=max(0,min(parent.winfo_rootx()+(parent.winfo_width()-width)//2,dialog.winfo_screenwidth()-width))
        y=max(0,min(parent.winfo_rooty()+(parent.winfo_height()-height)//2,dialog.winfo_screenheight()-height))
        dialog.geometry(f'{width}x{height}+{x}+{y}')
        barra_escura(dialog)
        dialog.deiconify()
        dialog.wait_visibility()
        dialog.grab_set()
        (cancel if confirmar else ok).focus_set()
        try:
            parent.wait_window(dialog)
        finally:
            if grab and grab.winfo_exists(): grab.grab_set()
            if anterior and anterior.winfo_exists(): anterior.focus_set()
        return result

    def showwarning(self,title,message,parent):
        return self.abrir(title,message,parent,tipo='Confira os dados')
    def showinfo(self,title,message,parent):
        return self.abrir(title,message,parent,tipo='Informação')
    def showerror(self,title,message,parent):
        return self.abrir(title,message,parent,tipo='Não foi possível concluir')
    def askyesno(self,title,message,parent):
        return self.abrir(title,message,parent,confirmar=True)


messagebox=Dialogos()


class Movimento:
    """Anima conteúdo sem bloquear eventos nem alterar valores financeiros."""
    def __init__(self,root):
        self.root=root
        self.jobs={}

    def cancelar(self):
        for job in self.jobs.values():
            self.root.after_cancel(job)
        self.jobs.clear()

    def entrar(self,container,chave='tela',direcao=1):
        if chave in self.jobs:
            self.root.after_cancel(self.jobs.pop(chave))
        def encontrar(widget):
            found=[]
            for child in widget.winfo_children():
                if isinstance(child,Panel): found.append(child)
                found.extend(encontrar(child))
            return found
        panels=encontrar(container)
        inicio=time.monotonic()
        def frame():
            self.jobs.pop(chave,None)
            if not container.winfo_exists(): return
            t=min(1,(time.monotonic()-inicio)/0.20)
            offset=round(16*direcao*(1-t)**3)
            for p in panels:
                if p.winfo_exists():
                    p.coords(p.window,p.padding+offset,p.padding)
            if t<1:
                self.jobs[chave]=self.root.after(16,frame)
        self.jobs[chave]=self.root.after_idle(frame)
