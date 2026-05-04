"""
Backup Tool — Interface gráfica.
Execute: python gui.py
"""

import queue
import sys
import threading
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

import drives
import profiles as prof_mod
from backup import run_backup
from profiles import Profile


def _resource(filename: str) -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys._MEIPASS) / filename
    return Path(__file__).parent / filename


ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")

_SEL_COLOR = "#1f538d"
_IDLE_COLOR = "transparent"


# ── Profile editor dialog ─────────────────────────────────────────────────────

class ProfileDialog(ctk.CTkToplevel):
    """Modal dialog for creating / editing a profile."""

    def __init__(self, parent, profile: Profile | None = None):
        super().__init__(parent)
        self.title("Editar Profile" if profile else "Novo Profile")
        self.geometry("460x320")
        self.resizable(False, False)
        self.grab_set()
        self.focus()

        self.result: Profile | None = None
        self._profile = profile

        pad = {"padx": 20, "pady": 6}

        ctk.CTkLabel(self, text="Nome do profile",
                     font=ctk.CTkFont(weight="bold")).pack(anchor="w", **pad)
        self._name = ctk.CTkEntry(self, width=400, placeholder_text="Ex: Fotos RAW")
        self._name.pack(**pad)
        if profile:
            self._name.insert(0, profile.name)

        ctk.CTkLabel(self, text="Extensões (separadas por vírgula)",
                     font=ctk.CTkFont(weight="bold")).pack(anchor="w", **pad)
        self._exts = ctk.CTkEntry(self, width=400,
                                   placeholder_text="Ex: arw, nef, cr2, jpg")
        self._exts.pack(**pad)
        if profile:
            self._exts.insert(0, ", ".join(e.lstrip(".") for e in profile.extensions))

        ctk.CTkLabel(self, text="Pasta destino",
                     font=ctk.CTkFont(weight="bold")).pack(anchor="w", **pad)
        dest_row = ctk.CTkFrame(self, fg_color="transparent")
        dest_row.pack(fill="x", padx=20, pady=6)
        dest_row.grid_columnconfigure(0, weight=1)
        self._dest = ctk.CTkEntry(dest_row, placeholder_text="Selecione a pasta de destino")
        self._dest.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ctk.CTkButton(dest_row, text="...", width=36,
                      command=self._browse).grid(row=0, column=1)
        if profile:
            self._dest.insert(0, profile.destination)

        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(fill="x", padx=20, pady=(16, 0))
        ctk.CTkButton(btn_row, text="Cancelar", fg_color="gray30",
                      hover_color="gray20",
                      command=self.destroy).pack(side="right", padx=(8, 0))
        ctk.CTkButton(btn_row, text="Salvar",
                      command=self._save).pack(side="right")

    def _browse(self) -> None:
        path = filedialog.askdirectory(title="Pasta destino do backup")
        if path:
            self._dest.delete(0, "end")
            self._dest.insert(0, path)

    def _save(self) -> None:
        name = self._name.get().strip()
        exts = [e.strip() for e in self._exts.get().split(",")]
        dest = self._dest.get().strip()

        if not name:
            messagebox.showerror("Erro", "Informe o nome do profile.", parent=self)
            return
        if not dest:
            messagebox.showerror("Erro", "Selecione a pasta destino.", parent=self)
            return

        pid = self._profile.id if self._profile else ""
        self.result = Profile(name=name, extensions=exts, destination=dest, id=pid)
        self.destroy()


# ── Main app ──────────────────────────────────────────────────────────────────

class BackupApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Backup Tool")
        self.geometry("1120x700")
        self.minsize(900, 580)
        self.resizable(True, True)

        icon = _resource("icon.ico")
        if icon.exists():
            self.iconbitmap(str(icon))

        self._profiles: list[Profile] = prof_mod.load()
        self._selected_idx: int | None = None
        self._queue: queue.Queue = queue.Queue()
        self._running = False
        self._stop_flag: list = []
        self._drive_list: list[tuple[str, str]] = []

        self._build_ui()
        self._refresh_profile_list()
        self._poll_queue()
        self._auto_detect_drives()
        self._poll_drives()

    # ── UI construction ───────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self._build_sidebar()
        self._build_main_panel()
        self._build_bottom_bar()

    def _build_sidebar(self) -> None:
        sb = ctk.CTkFrame(self, width=290, corner_radius=0)
        sb.grid(row=0, column=0, rowspan=2, sticky="nsew")
        sb.grid_rowconfigure(4, weight=1)
        sb.grid_propagate(False)

        ctk.CTkLabel(sb, text="🗂  Backup Tool",
                     font=ctk.CTkFont(size=20, weight="bold")).grid(
            row=0, column=0, padx=20, pady=(18, 2), sticky="w")
        ctk.CTkLabel(sb, text="Backup automático de mídia",
                     font=ctk.CTkFont(size=12), text_color="gray").grid(
            row=1, column=0, padx=20, pady=(0, 10), sticky="w")
        self._div(sb, row=2)

        ctk.CTkLabel(sb, text="Profiles",
                     font=ctk.CTkFont(size=13, weight="bold")).grid(
            row=3, column=0, padx=20, pady=(10, 4), sticky="w")

        # Scrollable profile list
        self._prof_scroll = ctk.CTkScrollableFrame(sb, fg_color="#1a1a1a")
        self._prof_scroll.grid(row=4, column=0, sticky="nsew", padx=8, pady=(0, 6))
        self._prof_scroll.grid_columnconfigure(0, weight=1)

        self._div(sb, row=5)

        # Profile action buttons
        btn_row = ctk.CTkFrame(sb, fg_color="transparent")
        btn_row.grid(row=6, column=0, padx=8, pady=(6, 10), sticky="ew")
        btn_row.grid_columnconfigure((0, 1, 2), weight=1)
        ctk.CTkButton(btn_row, text="＋ Novo", width=80,
                      command=self._new_profile).grid(row=0, column=0, padx=2)
        self._edit_btn = ctk.CTkButton(btn_row, text="✏ Editar", width=80,
                                        state="disabled",
                                        command=self._edit_profile)
        self._edit_btn.grid(row=0, column=1, padx=2)
        self._del_btn = ctk.CTkButton(btn_row, text="🗑 Excluir", width=80,
                                       fg_color="#6b0000", hover_color="#4a0000",
                                       state="disabled",
                                       command=self._delete_profile)
        self._del_btn.grid(row=0, column=2, padx=2)

        self._div(sb, row=7)

        # Profile detail preview
        self._detail_frame = ctk.CTkFrame(sb, fg_color="transparent")
        self._detail_frame.grid(row=8, column=0, padx=12, pady=(8, 16), sticky="ew")
        self._lbl_exts = ctk.CTkLabel(self._detail_frame, text="",
                                       font=ctk.CTkFont(size=11),
                                       text_color="gray", wraplength=240,
                                       justify="left", anchor="w")
        self._lbl_exts.pack(fill="x")
        self._lbl_dest = ctk.CTkLabel(self._detail_frame, text="",
                                       font=ctk.CTkFont(size=11),
                                       text_color="#8888cc", wraplength=240,
                                       justify="left", anchor="w")
        self._lbl_dest.pack(fill="x", pady=(2, 0))

    def _build_main_panel(self) -> None:
        panel = ctk.CTkFrame(self, corner_radius=0, fg_color="transparent")
        panel.grid(row=0, column=1, sticky="nsew", padx=0)
        panel.grid_rowconfigure(2, weight=1)
        panel.grid_columnconfigure(0, weight=1)

        # ── Source selection ──────────────────────────────────────────────────
        src_frame = ctk.CTkFrame(panel)
        src_frame.grid(row=0, column=0, sticky="ew", padx=16, pady=(16, 8))
        src_frame.grid_columnconfigure(1, weight=1)

        ctk.CTkLabel(src_frame, text="Origem",
                     font=ctk.CTkFont(size=13, weight="bold")).grid(
            row=0, column=0, columnspan=4, padx=16, pady=(10, 6), sticky="w")

        # Radio: removable device
        self._src_mode = ctk.StringVar(value="device")
        ctk.CTkRadioButton(src_frame, text="Dispositivo removível",
                           variable=self._src_mode, value="device",
                           command=self._on_src_mode).grid(
            row=1, column=0, padx=(16, 8), pady=(0, 10), sticky="w")

        self._drive_var = ctk.StringVar(value="Nenhum dispositivo encontrado")
        self._drive_menu = ctk.CTkOptionMenu(
            src_frame, variable=self._drive_var,
            values=["Nenhum dispositivo encontrado"], width=220,
            command=lambda _: None)
        self._drive_menu.grid(row=1, column=1, padx=(0, 6), pady=(0, 10), sticky="w")
        ctk.CTkButton(src_frame, text="↻", width=36,
                      command=self._refresh_drives).grid(
            row=1, column=2, padx=(0, 16), pady=(0, 10))

        # Radio: custom folder
        ctk.CTkRadioButton(src_frame, text="Pasta:",
                           variable=self._src_mode, value="folder",
                           command=self._on_src_mode).grid(
            row=2, column=0, padx=(16, 8), pady=(0, 12), sticky="w")
        self._folder_var = ctk.StringVar()
        folder_entry = ctk.CTkEntry(src_frame, textvariable=self._folder_var,
                                    placeholder_text="Selecione a pasta de origem...",
                                    width=220)
        folder_entry.grid(row=2, column=1, padx=(0, 6), pady=(0, 12), sticky="ew")
        ctk.CTkButton(src_frame, text="...", width=36,
                      command=self._browse_source).grid(
            row=2, column=2, padx=(0, 16), pady=(0, 12))

        self._on_src_mode()

        # ── Log header ────────────────────────────────────────────────────────
        ctk.CTkLabel(panel, text="Log de Backup",
                     font=ctk.CTkFont(size=13, weight="bold")).grid(
            row=1, column=0, padx=20, pady=(4, 4), sticky="w")

        # ── Log textbox ───────────────────────────────────────────────────────
        self._log_text = ctk.CTkTextbox(
            panel, font=ctk.CTkFont(family="Consolas", size=12),
            wrap="word", state="disabled")
        self._log_text.grid(row=2, column=0, sticky="nsew",
                            padx=(16, 16), pady=(0, 8))

        # ── Stats ─────────────────────────────────────────────────────────────
        stats = ctk.CTkFrame(panel, fg_color="transparent")
        stats.grid(row=3, column=0, sticky="ew", padx=16, pady=(0, 8))
        stats.grid_columnconfigure((0, 1, 2, 3), weight=1)
        self._st_total = self._stat(stats, "Total", "—", 0)
        self._st_copied = self._stat(stats, "Copiados", "—", 1)
        self._st_skipped = self._stat(stats, "Ignorados", "—", 2)
        self._st_errors = self._stat(stats, "Erros", "—", 3)

    def _stat(self, parent, label, value, col):
        f = ctk.CTkFrame(parent)
        f.grid(row=0, column=col, padx=4, sticky="ew")
        ctk.CTkLabel(f, text=label, font=ctk.CTkFont(size=11),
                     text_color="gray").pack(pady=(6, 0))
        v = ctk.CTkLabel(f, text=value, font=ctk.CTkFont(size=20, weight="bold"))
        v.pack(pady=(0, 6))
        return v

    def _build_bottom_bar(self) -> None:
        bar = ctk.CTkFrame(self, height=60, corner_radius=0)
        bar.grid(row=1, column=1, sticky="ew")
        bar.grid_columnconfigure(0, weight=1)
        bar.grid_propagate(False)

        self._progress = ctk.CTkProgressBar(bar, height=8)
        self._progress.set(0)
        self._progress.grid(row=0, column=0, padx=16, pady=(10, 2), sticky="ew")

        bottom = ctk.CTkFrame(bar, fg_color="transparent")
        bottom.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 6))
        bottom.grid_columnconfigure(0, weight=1)

        self._status_lbl = ctk.CTkLabel(
            bottom, text="Selecione um profile e inicie o backup.",
            font=ctk.CTkFont(size=12), text_color="gray")
        self._status_lbl.grid(row=0, column=0, sticky="w")

        self._stop_btn = ctk.CTkButton(
            bottom, text="⏹ Parar", width=110,
            fg_color="#8B0000", hover_color="#6B0000",
            state="disabled", command=self._stop)
        self._stop_btn.grid(row=0, column=1, padx=(8, 0))

        self._start_btn = ctk.CTkButton(
            bottom, text="▶  Iniciar Backup", width=150,
            font=ctk.CTkFont(size=14, weight="bold"),
            command=self._start)
        self._start_btn.grid(row=0, column=2, padx=(8, 0))

    def _div(self, parent, row: int) -> None:
        ctk.CTkFrame(parent, height=1, fg_color="#3a3a3a").grid(
            row=row, column=0, sticky="ew", padx=12)

    # ── Profile list rendering ────────────────────────────────────────────────

    def _refresh_profile_list(self) -> None:
        for w in self._prof_scroll.winfo_children():
            w.destroy()

        for i, p in enumerate(self._profiles):
            row = ctk.CTkFrame(self._prof_scroll, fg_color=_IDLE_COLOR,
                               cursor="hand2")
            row.grid(row=i, column=0, sticky="ew", pady=2)
            row.grid_columnconfigure(0, weight=1)
            ctk.CTkLabel(row, text=p.name,
                         font=ctk.CTkFont(size=13, weight="bold"),
                         anchor="w").grid(row=0, column=0, padx=10,
                                          pady=(6, 1), sticky="w")
            ctk.CTkLabel(row,
                         text=p.extensions_display,
                         font=ctk.CTkFont(size=11), text_color="gray",
                         anchor="w").grid(row=1, column=0, padx=10,
                                          pady=(0, 6), sticky="w")
            row.bind("<Button-1>", lambda e, idx=i: self._select_profile(idx))
            for child in row.winfo_children():
                child.bind("<Button-1>", lambda e, idx=i: self._select_profile(idx))

        if self._selected_idx is not None and self._selected_idx < len(self._profiles):
            self._select_profile(self._selected_idx)
        else:
            self._selected_idx = None
            self._update_action_btns()

    def _select_profile(self, idx: int) -> None:
        rows = self._prof_scroll.winfo_children()
        for i, row in enumerate(rows):
            row.configure(fg_color=_SEL_COLOR if i == idx else _IDLE_COLOR)

        self._selected_idx = idx
        p = self._profiles[idx]
        self._lbl_exts.configure(text=f"Ext: {p.extensions_display}")
        self._lbl_dest.configure(text=f"→  {p.destination}")
        self._update_action_btns()

    def _update_action_btns(self) -> None:
        state = "normal" if self._selected_idx is not None else "disabled"
        self._edit_btn.configure(state=state)
        self._del_btn.configure(state=state)

    # ── Profile CRUD ──────────────────────────────────────────────────────────

    def _new_profile(self) -> None:
        dlg = ProfileDialog(self)
        self.wait_window(dlg)
        if dlg.result:
            self._profiles.append(dlg.result)
            prof_mod.save(self._profiles)
            self._selected_idx = len(self._profiles) - 1
            self._refresh_profile_list()

    def _edit_profile(self) -> None:
        if self._selected_idx is None:
            return
        dlg = ProfileDialog(self, self._profiles[self._selected_idx])
        self.wait_window(dlg)
        if dlg.result:
            self._profiles[self._selected_idx] = dlg.result
            prof_mod.save(self._profiles)
            self._refresh_profile_list()

    def _delete_profile(self) -> None:
        if self._selected_idx is None:
            return
        name = self._profiles[self._selected_idx].name
        if not messagebox.askyesno("Confirmar", f'Excluir o profile "{name}"?'):
            return
        self._profiles.pop(self._selected_idx)
        self._selected_idx = None
        prof_mod.save(self._profiles)
        self._lbl_exts.configure(text="")
        self._lbl_dest.configure(text="")
        self._refresh_profile_list()

    # ── Source / drive controls ───────────────────────────────────────────────

    def _on_src_mode(self) -> None:
        is_device = self._src_mode.get() == "device"
        self._drive_menu.configure(state="normal" if is_device else "disabled")

    def _browse_source(self) -> None:
        path = filedialog.askdirectory(title="Selecione a pasta de origem")
        if path:
            self._folder_var.set(path)
            self._src_mode.set("folder")
            self._on_src_mode()

    def _refresh_drives(self) -> None:
        self._auto_detect_drives()

    def _auto_detect_drives(self) -> None:
        found = drives.list_removable()
        if found == self._drive_list:
            return
        self._drive_list = found
        if found:
            labels = [label for _, label in found]
            self._drive_menu.configure(values=labels)
            self._drive_var.set(labels[-1])  # most recent = last
            self._drive_menu.configure(state="normal")
        else:
            self._drive_menu.configure(values=["Nenhum dispositivo encontrado"])
            self._drive_var.set("Nenhum dispositivo encontrado")

    def _poll_drives(self) -> None:
        self._auto_detect_drives()
        self.after(3000, self._poll_drives)

    def _get_source_path(self) -> str | None:
        if self._src_mode.get() == "device":
            label = self._drive_var.get()
            match = [path for path, lbl in self._drive_list if lbl == label]
            return match[0] if match else None
        else:
            return self._folder_var.get() or None

    # ── Backup execution ──────────────────────────────────────────────────────

    def _start(self) -> None:
        if self._running:
            return
        if self._selected_idx is None:
            messagebox.showerror("Erro", "Selecione um profile antes de iniciar.")
            return
        source = self._get_source_path()
        if not source:
            messagebox.showerror("Erro", "Selecione a origem do backup.")
            return

        self._running = True
        self._stop_flag.clear()
        self._start_btn.configure(state="disabled", text="Executando...")
        self._stop_btn.configure(state="normal")
        self._progress.set(0)
        for s in (self._st_total, self._st_copied, self._st_skipped, self._st_errors):
            s.configure(text="—")
        self._log_clear()

        profile = self._profiles[self._selected_idx]
        threading.Thread(
            target=self._worker, args=(source, profile), daemon=True
        ).start()

    def _stop(self) -> None:
        self._stop_flag.append(1)
        self._queue.put(("log", "⏹ Parando..."))

    def _worker(self, source: str, profile: Profile) -> None:
        try:
            result = run_backup(
                source=source,
                profile=profile,
                log_callback=lambda m: self._queue.put(("log", m)),
                progress_callback=lambda cur, total, name: self._queue.put(
                    ("progress", cur, total, name)),
                stop_flag=self._stop_flag,
            )
            self._queue.put(("done", result))
        except Exception as exc:
            import traceback
            self._queue.put(("error", f"{exc}\n\n{traceback.format_exc()}"))

    # ── Queue polling ─────────────────────────────────────────────────────────

    def _poll_queue(self) -> None:
        try:
            while True:
                msg = self._queue.get_nowait()
                kind = msg[0]
                if kind == "log":
                    self._log(msg[1])
                elif kind == "progress":
                    _, cur, total, name = msg
                    self._progress.set(cur / total if total else 0)
                    self._status_lbl.configure(text=name)
                elif kind == "done":
                    self._on_done(msg[1])
                elif kind == "error":
                    self._on_error(msg[1])
        except queue.Empty:
            pass
        self.after(80, self._poll_queue)

    def _on_done(self, result: dict) -> None:
        self._running = False
        self._stop_flag.clear()
        self._start_btn.configure(state="normal", text="▶  Iniciar Backup")
        self._stop_btn.configure(state="disabled")
        self._progress.set(1.0)
        self._status_lbl.configure(text="Concluído!")

        self._st_total.configure(text=str(result["total"]))
        self._st_copied.configure(text=str(result["copied"]))
        self._st_skipped.configure(text=str(result["skipped"]))
        self._st_errors.configure(text=str(result["errors"]))

        dest = result["destination"]
        messagebox.showinfo(
            "Backup concluído!",
            f"Copiados: {result['copied']}\n"
            f"Ignorados (já existiam): {result['skipped']}\n"
            f"Erros: {result['errors']}\n\n"
            f"Pasta:\n{dest}",
        )

    def _on_error(self, error: str) -> None:
        self._running = False
        self._stop_flag.clear()
        self._start_btn.configure(state="normal", text="▶  Iniciar Backup")
        self._stop_btn.configure(state="disabled")
        self._status_lbl.configure(text="Erro!")
        self._log(f"ERRO: {error}")
        messagebox.showerror("Erro", error[:600])

    def _log(self, msg: str) -> None:
        self._log_text.configure(state="normal")
        self._log_text.insert("end", msg + "\n")
        self._log_text.see("end")
        self._log_text.configure(state="disabled")

    def _log_clear(self) -> None:
        self._log_text.configure(state="normal")
        self._log_text.delete("1.0", "end")
        self._log_text.configure(state="disabled")


if __name__ == "__main__":
    try:
        app = BackupApp()
        app.mainloop()
    except Exception as exc:
        import traceback
        import tkinter as tk
        from tkinter import messagebox
        _root = tk.Tk()
        _root.withdraw()
        messagebox.showerror("Erro ao iniciar", f"{exc}\n\n{traceback.format_exc()}")
        _root.destroy()
