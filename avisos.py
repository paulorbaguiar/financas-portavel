"""Avisos e confirmações no mesmo tema, preservando a modalidade anterior."""
from material_ui import Frame, texto
import tkinter as tk
from tkinter import ttk
from material_ui import BG, Button, texto, barra_escura, aparecer


class Avisos:
    def abrir(self,title,message,parent,confirmar=False):
        dialog=tk.Toplevel(parent)
        dialog.withdraw()
        dialog.title(title)
        dialog.configure(bg=BG)
        dialog.transient(parent)
        dialog.resizable(False,False)
        anterior=parent.focus_get()
        grab=parent.grab_current()
        resultado=False
        body=Frame(dialog,padding=24)
        body.pack(fill='both',expand=True)
        texto(body,title,size=20,bold=True,wraplength=460,justify='center',anchor='center').pack(fill='x')
        texto(body,message,wraplength=460,justify='center',anchor='center').pack(fill='x',pady=(16,20))
        actions=Frame(body);actions.pack(anchor='center')

        def fechar(valor=False):
            nonlocal resultado
            resultado=valor
            dialog.destroy()

        cancel=None
        if confirmar:
            cancel=Button(actions,'Cancelar',fechar)
            cancel.pack(side='left',padx=6)
        ok=Button(actions,'Confirmar' if confirmar else 'Entendi',lambda:fechar(True))
        ok.pack(side='right',padx=6)
        dialog.protocol('WM_DELETE_WINDOW',fechar)
        dialog.bind('<Escape>',lambda e:fechar())
        dialog.update_idletasks()
        width=max(520,dialog.winfo_reqwidth())
        height=dialog.winfo_reqheight()
        x=max(0,min(parent.winfo_rootx()+(parent.winfo_width()-width)//2,dialog.winfo_screenwidth()-width))
        y=max(0,min(parent.winfo_rooty()+(parent.winfo_height()-height)//2,dialog.winfo_screenheight()-height))
        dialog.geometry(f'{width}x{height}+{x}+{y}')
        aparecer(dialog)
        dialog.deiconify();dialog.update_idletasks();barra_escura(dialog)
        dialog.grab_set()
        (cancel if confirmar else ok).focus_set()
        try:
            parent.wait_window(dialog)
        finally:
            if grab and grab.winfo_exists(): grab.grab_set()
            if anterior and anterior.winfo_exists(): anterior.focus_set()
        return resultado

    def showwarning(self,title,message,parent):
        return self.abrir(title,message,parent)

    def showinfo(self,title,message,parent):
        return self.abrir(title,message,parent)

    def showerror(self,title,message,parent):
        return self.abrir(title,message,parent)

    def askyesno(self,title,message,parent):
        return self.abrir(title,message,parent,True)


messagebox=Avisos()
