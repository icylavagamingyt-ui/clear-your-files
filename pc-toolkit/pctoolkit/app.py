import os
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from . import analyzer, cleaner, renamer

def size_text(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.1f} {unit}"
        n /= 1024

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("PC Toolkit")
        self.geometry("900x560")
        self.groups, self.temp, self.buttons = [], [], []
        tabs = ttk.Notebook(self)
        tabs.pack(fill="both", expand=True, padx=8, pady=8)
        self.dupes = self.make_tab(tabs, "Duplicates", [
            ("Choose folder and scan", self.scan_dupes),
            ("Recycle marked files", self.clean_dupes),
            ("Show in File Explorer", lambda: self.reveal(self.dupes))])
        self.dupes.bind("<Double-1>", self.toggle)
        self.temps = self.make_tab(tabs, "Temporary files", [
            ("Scan temp files", self.scan_temp),
            ("Delete permanently", self.clean_temp)])
        self.large = self.make_tab(tabs, "Large files", [
            ("Choose folder and scan", self.scan_large),
            ("Recycle selected", self.clean_large),
            ("Show in File Explorer", lambda: self.reveal(self.large))])
        self.large.heading("#0", text="File (Ctrl+click to select several)")
        ttk.Label(self.large.master, text="Minimum size (MB)").pack(before=self.large, anchor="w")
        self.min_mb = tk.StringVar(value="100")
        ttk.Entry(self.large.master, textvariable=self.min_mb, width=10).pack(
            before=self.large, anchor="w", pady=(0, 8))
        self.storage = self.make_tab(tabs, "Storage", [
            ("Choose folder and analyze", self.scan_storage)])
        self.types = self.make_tab(tabs, "File types", [])
        for tree, title in ((self.storage, "Folder"), (self.types, "Type (analyze on the Storage tab)")):
            tree.heading("#0", text=title)
            tree.heading("action", text="Share")
            tree.column("action", width=140)
        self.empty = self.make_tab(tabs, "Empty folders", [
            ("Choose folder and scan", self.scan_empty),
            ("Recycle selected", self.clean_empty),
            ("Show in File Explorer", lambda: self.reveal(self.empty))])
        self.empty.heading("#0", text="Folder (Ctrl+click to select several)")
        self.names = self.make_tab(tabs, "Rename", [
            ("Choose folder", self.choose_rename),
            ("Preview", self.preview_rename),
            ("Rename files", self.do_rename),
            ("Undo last rename", self.undo_rename)])
        self.names.heading("#0", text="Current name")
        self.names.heading("action", text="New name")
        self.names.column("#0", width=380)
        self.names.column("action", width=380, stretch=True)
        self.names.column("size", width=0, stretch=False)
        form = ttk.Frame(self.names.master)
        form.pack(before=self.names, fill="x", pady=(0, 8))
        self.fields = {}
        for key, label in (("find", "Find"), ("replace", "Replace with"),
                           ("prefix", "Add before"), ("suffix", "Add after")):
            ttk.Label(form, text=label).pack(side="left")
            self.fields[key] = tk.StringVar()
            ttk.Entry(form, textvariable=self.fields[key], width=12).pack(side="left", padx=(4, 10))
        self.number = tk.BooleanVar()
        ttk.Checkbutton(form, text="Number files", variable=self.number).pack(side="left")
        self.rename_folder, self.rename_plan, self.undo = "", None, None
        self.status = tk.StringVar(value="Scan first. Nothing is deleted without your confirmation.")
        ttk.Label(self, textvariable=self.status).pack(anchor="w", padx=10, pady=(0, 8))

    def make_tab(self, tabs, name, actions):
        frame = ttk.Frame(tabs, padding=8)
        tabs.add(frame, text=name)
        bar = ttk.Frame(frame)
        bar.pack(fill="x", pady=(0, 8))
        for label, command in actions:
            b = ttk.Button(bar, text=label, command=command)
            b.pack(side="left", padx=(0, 8))
            self.buttons.append(b)
        tree = ttk.Treeview(frame, columns=("action", "size"))
        for col, title, width in (("#0", "File (double-click a duplicate to keep or remove)", 650),
                                  ("action", "Action", 90), ("size", "Size", 90)):
            tree.heading(col, text=title)
            tree.column(col, width=width, stretch=col == "#0")
        scroll = ttk.Scrollbar(frame, command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")
        tree.pack(fill="both", expand=True)
        return tree

    def run(self, message, work, done):
        """Run slow work in a thread so the window stays responsive."""
        result = {}
        def target():
            try:
                result["value"] = work()
            except Exception as e:
                result["error"] = e
        def poll():
            if thread.is_alive():
                return self.after(100, poll)
            for b in self.buttons:
                b.state(["!disabled"])
            if "error" in result:
                self.status.set("Stopped.")
                messagebox.showerror("PC Toolkit", str(result["error"]))
            else:
                done(result["value"])
        for b in self.buttons:
            b.state(["disabled"])
        self.status.set(message)
        thread = threading.Thread(target=target, daemon=True)
        thread.start()
        poll()

    def scan_dupes(self):
        folder = filedialog.askdirectory()
        if folder:
            self.dupes.delete(*self.dupes.get_children())
            self.run("Scanning...", lambda: cleaner.find_duplicates(folder), self.show_dupes)

    def show_dupes(self, groups):
        self.groups = []
        for size, paths in groups:
            parent = self.dupes.insert("", "end", open=True,
                                       text=f"{len(paths)} identical files", values=("", size_text(size)))
            self.groups.append(parent)
            for i, path in enumerate(paths):
                self.dupes.insert(parent, "end", text=path,
                                  values=("Keep" if i == 0 else "Remove", size_text(size)))
        self.status.set(f"Found {len(groups)} duplicate groups. Review them before recycling.")

    def toggle(self, event):
        item = self.dupes.identify_row(event.y)
        if item and self.dupes.parent(item):
            new = "Remove" if self.dupes.set(item, "action") == "Keep" else "Keep"
            self.dupes.set(item, "action", new)
        return "break"

    def reveal(self, tree):
        item = tree.focus()
        path = tree.item(item, "text") if item else ""
        if not os.path.exists(path):
            self.status.set("Click a file first, then choose Show in File Explorer.")
            return
        subprocess.Popen(f'explorer /select,"{os.path.normpath(path)}"')

    def scan_large(self):
        try:
            min_mb = int(self.min_mb.get())
            if min_mb < 1:
                raise ValueError
        except ValueError:
            messagebox.showerror("PC Toolkit", "Enter a whole number of MB, 1 or more.")
            return
        folder = filedialog.askdirectory()
        if folder:
            self.large.delete(*self.large.get_children())
            self.run("Scanning...", lambda: cleaner.find_large(folder, min_mb), self.show_large)

    def show_large(self, files):
        for path, size in files:
            self.large.insert("", "end", text=path, values=("", size_text(size)))
        self.status.set(f"Found {len(files)} large files.")

    def clean_large(self):
        items = self.large.selection()
        if not items or not messagebox.askyesno("Confirm", f"Recycle {len(items)} selected files?"):
            return
        chosen = [(i, self.large.item(i, "text")) for i in items]
        def work():
            done = []
            for item, path in chosen:
                try:
                    cleaner.recycle(path)
                    done.append(item)
                except OSError:
                    pass
            return done
        def finished(done):
            self.large.delete(*done)
            self.status.set(f"Recycled {len(done)} files. Skipped {len(chosen) - len(done)}.")
        self.run("Recycling...", work, finished)

    def scan_storage(self):
        folder = filedialog.askdirectory()
        if folder:
            for tree in (self.storage, self.types):
                tree.delete(*tree.get_children())
            self.run("Analyzing...", lambda: analyzer.analyze(folder), self.show_storage)

    def show_storage(self, result):
        total = sum(size for _, size in result[0])
        for tree, rows in zip((self.storage, self.types), result):
            for name, size in rows:
                share = size / total if total else 0
                bar = "\u2588" * round(share * 10)
                tree.insert("", "end", text=name, values=(f"{bar} {share:.0%}", size_text(size)))
        self.status.set(f"Total: {size_text(total)}. System and app folders are not counted.")

    def scan_empty(self):
        folder = filedialog.askdirectory()
        if folder:
            self.empty.delete(*self.empty.get_children())
            self.run("Scanning...", lambda: analyzer.find_empty(folder), self.show_empty)

    def show_empty(self, folders):
        for path in folders:
            self.empty.insert("", "end", text=path)
        self.status.set(f"Found {len(folders)} empty folders. Some apps expect theirs to exist.")

    def clean_empty(self):
        items = self.empty.selection()
        if not items or not messagebox.askyesno("Confirm", f"Recycle {len(items)} selected folders?"):
            return
        chosen = [(i, self.empty.item(i, "text")) for i in items]
        def work():
            done = []
            for item, path in chosen:
                try:
                    analyzer.remove_empty(path)
                    done.append(item)
                except OSError:
                    pass
            return done
        def finished(done):
            self.empty.delete(*done)
            self.status.set(f"Recycled {len(done)} folders. Skipped {len(chosen) - len(done)}.")
        self.run("Recycling...", work, finished)

    def choose_rename(self):
        folder = filedialog.askdirectory()
        if folder:
            self.rename_folder = folder
            self.preview_rename()

    def preview_rename(self):
        self.names.delete(*self.names.get_children())
        self.rename_plan = None
        if not self.rename_folder:
            self.status.set("Choose a folder first.")
            return
        values = {key: var.get() for key, var in self.fields.items()}
        try:
            pairs = renamer.plan(self.rename_folder, number=self.number.get(), **values)
        except (OSError, ValueError) as e:
            messagebox.showerror("PC Toolkit", str(e))
            return
        for old, new in pairs:
            self.names.insert("", "end", text=old, values=(new, ""))
        self.rename_plan = (self.rename_folder, pairs)
        self.status.set(f"{len(pairs)} files in {self.rename_folder} would be renamed.")

    def do_rename(self):
        if not self.rename_plan or not self.rename_plan[1]:
            self.status.set("Preview some changes first.")
            return
        folder, pairs = self.rename_plan
        if not messagebox.askyesno("Confirm", f"Rename {len(pairs)} files in {folder}?"):
            return
        try:
            renamer.apply(folder, pairs)
        except OSError as e:
            messagebox.showerror("PC Toolkit", str(e))
            return
        self.undo = (folder, [(new, old) for old, new in pairs])
        self.rename_plan = None
        self.names.delete(*self.names.get_children())
        self.status.set(f"Renamed {len(pairs)} files. You can undo until you close the app.")

    def undo_rename(self):
        if not self.undo:
            self.status.set("Nothing to undo.")
            return
        try:
            renamer.apply(*self.undo)
        except OSError as e:
            messagebox.showerror("PC Toolkit", str(e))
            return
        self.undo = self.rename_plan = None
        self.names.delete(*self.names.get_children())
        self.status.set("Original names restored.")

    def clean_dupes(self):
        plan, skipped = [], 0
        for group in self.groups:
            rows = self.dupes.get_children(group)
            keep = [self.dupes.item(r, "text") for r in rows if self.dupes.set(r, "action") == "Keep"]
            remove = [self.dupes.item(r, "text") for r in rows if self.dupes.set(r, "action") == "Remove"]
            if not keep:
                skipped += 1
            elif remove:
                plan.append((keep[0], remove))
        count = sum(len(r) for _, r in plan)
        note = f"\n{skipped} groups with nothing marked Keep will be left alone." if skipped else ""
        if not count or not messagebox.askyesno("Confirm", f"Recycle {count} files?{note}"):
            return
        def work():
            done = failed = 0
            for keep, remove in plan:
                try:
                    d, f = cleaner.remove_duplicates(keep, remove)
                except OSError:
                    d, f = 0, len(remove)
                done, failed = done + d, failed + f
            return done, failed
        def finished(result):
            self.dupes.delete(*self.dupes.get_children())
            self.groups = []
            self.status.set(f"Recycled {result[0]} files. Skipped {result[1]}.")
        self.run("Recycling...", work, finished)

    def scan_temp(self):
        self.temps.delete(*self.temps.get_children())
        self.run("Scanning temp folders...", cleaner.find_temp, self.show_temp)

    def show_temp(self, files):
        self.temp = files
        for path, size in files:
            self.temps.insert("", "end", text=path, values=("Delete", size_text(size)))
        total = size_text(sum(s for _, s in files))
        self.status.set(f"{len(files)} temp files older than 24 hours ({total}).")

    def clean_temp(self):
        if not self.temp or not messagebox.askyesno(
                "Confirm", f"Permanently delete {len(self.temp)} temp files? This cannot be undone."):
            return
        def finished(result):
            self.temps.delete(*self.temps.get_children())
            self.temp = []
            self.status.set(f"Deleted {result[0]} files. Skipped {result[1]} in use or protected.")
        files = list(self.temp)
        self.run("Deleting...", lambda: cleaner.delete_temp(files), finished)
