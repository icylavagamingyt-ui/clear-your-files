import os
import subprocess
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from . import cleaner

def size_text(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.1f} {unit}"
        n /= 1024

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("PC Toolkit: Cleaner")
        self.geometry("900x560")
        self.groups, self.temp, self.buttons = [], [], []
        tabs = ttk.Notebook(self)
        tabs.pack(fill="both", expand=True, padx=8, pady=8)
        self.dupes = self.make_tab(tabs, "Duplicates", [
            ("Choose folder and scan", self.scan_dupes),
            ("Recycle marked files", self.clean_dupes),
            ("Show in File Explorer", self.reveal)])
        self.dupes.bind("<Double-1>", self.toggle)
        self.temps = self.make_tab(tabs, "Temporary files", [
            ("Scan temp files", self.scan_temp),
            ("Delete permanently", self.clean_temp)])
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

    def reveal(self):
        item = self.dupes.focus()
        if not item or not self.dupes.parent(item):
            self.status.set("Click a file first, then choose Show in File Explorer.")
            return
        path = os.path.normpath(self.dupes.item(item, "text"))
        subprocess.Popen(f'explorer /select,"{path}"')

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
