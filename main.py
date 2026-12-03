"""Interfaz gráfica para revisar secuencias de facturas PDF."""

import re
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from tkinter import filedialog, messagebox, ttk

from analyzer import analyze
from file_reader import read_folder, read_pasted, read_txt
from report_generator import export, missing_lines, status, summary

PAGE_SIZE = 500


def read_limit(raw):
    value = raw.strip()
    if not value:
        return None
    if not re.fullmatch(r"[0-9]+", value):
        raise ValueError("Los límites deben ser números enteros no negativos.")
    return int(value)


def text_area(parent, height):
    frame = ttk.Frame(parent)
    widget = tk.Text(frame, height=height, width=1, wrap="none", undo=False,
                     background="#ffffff", foreground="#17283b", relief="flat",
                     padx=10, pady=7, font=("Consolas", 11))
    vertical = ttk.Scrollbar(frame, command=widget.yview)
    horizontal = ttk.Scrollbar(frame, orient="horizontal", command=widget.xview)
    widget.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
    widget.grid(row=0, column=0, sticky="nsew")
    vertical.grid(row=0, column=1, sticky="ns")
    horizontal.grid(row=1, column=0, sticky="ew")
    frame.rowconfigure(0, weight=1)
    frame.columnconfigure(0, weight=1)
    return frame, widget


class App:
    def __init__(self, root):
        self.root = root
        self.pool = ThreadPoolExecutor(max_workers=1)
        self.future = None
        self.result = None
        self.result_source = None
        self.source = None
        self.mode = "paste"
        self.page = 0
        self.controls = []

        root.title("Analizador de facturas PDF")
        root.geometry("1000x770")
        root.minsize(730, 690)
        root.protocol("WM_DELETE_WINDOW", self.close)
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure(".", font=("Segoe UI", 10), background="#edf2f7", foreground="#17283b")
        style.configure("Title.TLabel", font=("Segoe UI", 23, "bold"))
        style.configure("Status.TLabel", font=("Segoe UI", 11, "bold"))
        style.configure("Primary.TButton", background="#155c8e", foreground="white", padding=(14, 7))
        style.map("Primary.TButton", background=[("disabled", "#687d90"), ("active", "#104970")])

        main = ttk.Frame(root, padding=18)
        main.pack(fill="both", expand=True)
        ttk.Label(main, text="Analizador de facturas PDF", style="Title.TLabel").pack(anchor="w")
        self.build_input(main)
        self.build_results(main)
        self.set_source("paste")
        self.show_result()

    def button(self, parent, label, command, group=None, **kwargs):
        button = ttk.Button(parent, text=label, command=command, **kwargs)
        button.pack(side="left", padx=(0, 6))
        if group is not None:
            group.append(button)
        return button

    def build_input(self, parent):
        frame = ttk.LabelFrame(parent, text="Origen y rango esperado", padding=10)
        frame.pack(fill="x", pady=(12, 8))
        sources = ttk.Frame(frame)
        sources.pack(fill="x")
        self.button(sources, "Seleccionar carpeta…", self.choose_folder, self.controls)
        self.button(sources, "Importar TXT…", self.choose_txt, self.controls)
        self.button(sources, "Pegar lista", lambda: self.set_source("paste"), self.controls)
        self.source_label = ttk.Label(frame)
        self.source_label.pack(anchor="w", pady=(6, 3))
        text_frame, self.input = text_area(frame, 5)
        text_frame.pack(fill="x")

        bounds = ttk.Frame(frame)
        bounds.pack(fill="x", pady=(7, 0))
        self.start = tk.StringVar()
        self.end = tk.StringVar()
        for label, variable in (("Inicio esperado", self.start), ("Fin esperado", self.end)):
            ttk.Label(bounds, text=label).pack(side="left")
            entry = ttk.Entry(bounds, textvariable=variable, width=12)
            entry.pack(side="left", padx=(5, 10))
            self.controls.append(entry)
            variable.trace_add("write", self.invalidate)
        ttk.Label(bounds, text="Vacío = automático").pack(side="left")

        actions = ttk.Frame(frame)
        actions.pack(fill="x", pady=(8, 0))
        self.button(actions, "ANALIZAR SECUENCIA", self.run, self.controls, style="Primary.TButton")
        self.button(actions, "Limpiar", self.clear, self.controls)
        self.input.bind("<<Modified>>", self.on_input_changed)

    def build_results(self, parent):
        frame = ttk.LabelFrame(parent, text="Resultados", padding=10)
        frame.pack(fill="both", expand=True)
        self.message = tk.StringVar()
        ttk.Label(frame, textvariable=self.message, style="Status.TLabel").pack(anchor="w")
        self.tabs = ttk.Notebook(frame)
        self.tabs.pack(fill="both", expand=True, pady=6)
        self.outputs = []
        for name in ("Resumen", "Facturas faltantes", "Duplicados", "Fuera del rango", "Archivos no reconocidos"):
            tab = ttk.Frame(self.tabs, padding=5)
            self.tabs.add(tab, text=name)
            output_frame, output = text_area(tab, 8)
            output_frame.pack(fill="both", expand=True)
            self.outputs.append(output)
        self.tabs.bind("<<NotebookTabChanged>>", self.reset_page)

        navigation = ttk.Frame(frame)
        navigation.pack(fill="x")
        self.previous = self.button(navigation, "Anterior", lambda: self.change_page(-1))
        self.next = self.button(navigation, "Siguiente", lambda: self.change_page(1))
        self.page_label = ttk.Label(navigation)
        self.page_label.pack(side="left")

        actions = ttk.Frame(frame)
        actions.pack(fill="x", pady=(7, 0))
        self.exports = []
        for label, kind in (("Informe TXT…", "txt"), ("Informe CSV…", "csv"), ("Faltantes TXT…", "missing")):
            self.button(actions, label, lambda kind=kind: self.save(kind), self.exports)
        self.copy_button = self.button(actions, "Copiar faltantes", self.copy_missing)

    def set_source(self, mode, path=None):
        self.mode, self.source = mode, path
        if path:
            prefix = "Carpeta" if mode == "folder" else "TXT"
            available = max(45, self.root.winfo_width() // 9)
            display = path if len(path) <= available else "…" + path[-available:]
            self.source_label.configure(text=f"{prefix} · {display}")
        else:
            self.source_label.configure(text="Pega un nombre de factura o una ruta por línea.")
        self.input.configure(state="normal" if mode == "paste" else "disabled")
        self.invalidate()
        if mode == "paste":
            self.input.focus_set()

    def choose_folder(self):
        path = filedialog.askdirectory(parent=self.root, mustexist=True)
        if path:
            self.set_source("folder", path)

    def choose_txt(self):
        path = filedialog.askopenfilename(parent=self.root, filetypes=[("Archivos TXT", "*.txt"), ("Todos", "*")])
        if path:
            self.set_source("txt", path)

    def on_input_changed(self, _event):
        if self.input.edit_modified():
            self.input.edit_modified(False)
            self.invalidate()

    def invalidate(self, *_args):
        if self.result is not None:
            self.result = None
            self.show_result()

    def clear(self):
        self.set_source("paste")
        self.input.delete("1.0", "end")
        self.start.set("")
        self.end.set("")
        self.show_result()

    def run(self):
        try:
            start, end = read_limit(self.start.get()), read_limit(self.end.get())
            if start is not None and end is not None and start > end:
                raise ValueError("El número inicial debe ser menor o igual que el final.")
        except ValueError as exc:
            messagebox.showerror("Rango inválido", str(exc), parent=self.root)
            return
        if self.mode == "paste":
            pasted = self.input.get("1.0", "end-1c")
            self.input.edit_modified(False)
            lines = read_pasted(pasted)
        elif self.mode == "folder":
            lines = read_folder(self.source)
        else:
            lines = read_txt(self.source)
        self.invalidate()
        self.result_source = self.source if self.mode == "txt" else None
        self.run_background(lambda: analyze(lines, start, end), self.accept_result, "Analizando…")

    def accept_result(self, result):
        self.result = result
        self.duplicate_rows = list(result.duplicates.items())
        self.tabs.select(0)
        self.show_result()

    def show_result(self):
        result = self.result
        self.message.set(status(result) if result else "Selecciona un origen y analiza la secuencia.")
        for button in self.exports:
            button.configure(state="normal" if result else "disabled")
        self.copy_button.configure(state="normal" if result and result.missing_count else "disabled")
        self.reset_page()

    def reset_page(self, _event=None):
        self.page = 0
        self.render_page()

    def change_page(self, amount):
        self.page += amount
        self.render_page()

    def render_page(self):
        selected = self.tabs.index("current")
        widget = self.outputs[selected]
        result = self.result
        offset = self.page * PAGE_SIZE
        stop = offset + PAGE_SIZE
        total, lines = 0, ()
        if result:
            if selected == 0:
                lines = (f"{label}: {'—' if value is None else value}" for label, value in summary(result))
            elif selected == 1:
                total = result.missing_count
                lines = map(str, result.missing_numbers(offset, PAGE_SIZE))
            elif selected == 2:
                total = len(result.duplicates)
                lines = (f"{n} · {count} apariciones" for n, count in self.duplicate_rows[offset:stop])
            elif selected == 3:
                total = len(result.outside)
                lines = (f"{n} · {result.counts[n]} apariciones" for n in result.outside[offset:stop])
            else:
                total = len(result.invalid)
                lines = (f"Línea {n} · {entry} — {reason}" for n, entry, reason in result.invalid[offset:stop])

        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", "\n".join(lines) or ("Sin registros." if result else ""))
        widget.configure(state="disabled")
        self.previous.configure(state="normal" if self.page else "disabled")
        self.next.configure(state="normal" if stop < total else "disabled")
        self.page_label.configure(text=f"{offset + 1}–{min(stop, total)} de {total}" if total else "")

    def save(self, kind):
        suffix = ".csv" if kind == "csv" else ".txt"
        path = filedialog.asksaveasfilename(
            parent=self.root, defaultextension=suffix,
            initialfile=("faltantes" if kind == "missing" else "informe") + suffix,
            filetypes=[(suffix[1:].upper(), "*" + suffix)],
        )
        if path:
            result, source = self.result, self.result_source
            self.run_background(lambda: export(result, path, kind, source),
                                lambda _: self.message.set("Informe guardado."),
                                "Guardando informe…")

    def copy_missing(self):
        result = self.result
        self.run_background(lambda: "".join(missing_lines(result)), self.set_clipboard,
                            "Preparando los faltantes…")

    def set_clipboard(self, value):
        self.root.clipboard_clear()
        self.root.clipboard_append(value)
        self.message.set("Facturas faltantes copiadas.")

    def run_background(self, operation, callback, message):
        for widget in (*self.controls, *self.exports, self.copy_button, self.input):
            widget.configure(state="disabled")
        self.message.set(message)
        self.future = self.pool.submit(operation)
        self.root.after(50, self.poll, callback)

    def poll(self, callback):
        if not self.future.done():
            self.root.after(50, self.poll, callback)
            return
        try:
            value = self.future.result()
            self.show_result()
            callback(value)
        except (OSError, ValueError, tk.TclError, MemoryError) as exc:
            self.show_result()
            messagebox.showerror("No se pudo completar la operación", str(exc) or type(exc).__name__, parent=self.root)
        finally:
            self.future = None
            for widget in self.controls:
                widget.configure(state="normal")
            self.input.configure(state="normal" if self.mode == "paste" else "disabled")

    def close(self):
        if self.future is not None:
            messagebox.showinfo("Operación en curso", "Espera a que termine la operación.", parent=self.root)
            return
        self.pool.shutdown(wait=False)
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
