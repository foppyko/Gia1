# -*- coding: utf-8 -*-
import os, tkinter as tk
from tkinter import ttk, messagebox, filedialog
import pyodbc
from PIL import Image, ImageTk
from datetime import datetime

CONN = "DRIVER={ODBC Driver 17 for SQL Server};SERVER=localhost\SQLEXPRESS;DATABASE=PixelDB;Trusted_Connection=yes;"
BG, ACC, ACC_D, TXT = "#F5F6FA", "#4A6A8A", "#3B5A7A", "#000000"
DISC_BG, NO_STOCK, OLD_PRICE, WHITE, GUEST = "#D9EAD3", "#D9D9D9", "#C00000", "#FFFFFF", "#8A8A8A"
F_MAIN, F_BOLD, F_TITLE = ("Arial", 12), ("Arial", 12, "bold"), ("Arial", 14, "bold")
PHOTO_W, PHOTO_H, MAX_W, MAX_H = 200, 150, 300, 200
APP_DIR = os.path.dirname(os.path.abspath(__file__))
ICON = os.path.join(APP_DIR, "icon.ico")
LOGO = os.path.join(APP_DIR, "logo.png")
PLACEHOLDER = os.path.join(APP_DIR, "picture.png")
IMG_DIR = "images"


def conn():
    c = pyodbc.connect(CONN); return c


def query(sql, params=(), fetch=True):
    c = conn()
    try:
        cur = c.cursor(); cur.execute(sql, params)
        if not fetch: c.commit(); return cur.rowcount
        cols = [x[0] for x in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]
    finally: c.close()


def auth(login, pwd):
    r = query("SELECT u.id, u.full_name, r.name FROM Users u JOIN Roles r ON u.role_id=r.id WHERE u.login=? AND u.password=?", (login, pwd))
    return r[0] if r else None


def get_products():
    return query("""SELECT p.id, p.article, p.name, c.name category, p.description, m.name manufacturer,
        s.name supplier, p.price, u.name unit, p.stock, p.discount, p.photo
        FROM Products p JOIN Categories c ON p.category_id=c.id JOIN Manufacturers m ON p.manufacturer_id=m.id
        JOIN Suppliers s ON p.supplier_id=s.id JOIN Units u ON p.unit_id=u.id ORDER BY p.id""")


def get_orders():
    return query("""SELECT o.id, o.article, os.name status, pp.address, o.order_date, o.delivery_date
        FROM Orders o JOIN OrderStatuses os ON o.status_id=os.id JOIN PickupPoints pp ON o.pickup_point_id=pp.id
        ORDER BY o.id""")


def get_refs(table):
    return query(f"SELECT id, name FROM {table} ORDER BY name")


def save_photo(src, article):
    os.makedirs(os.path.join(APP_DIR, IMG_DIR), exist_ok=True)
    ext = os.path.splitext(src)[1] or ".png"
    dst = os.path.join(APP_DIR, IMG_DIR, f"{article}{ext}")
    img = Image.open(src); img.thumbnail((MAX_W, MAX_H), Image.LANCZOS); img.save(dst)
    return os.path.join(IMG_DIR, f"{article}{ext}")


def load_img(path, size):
    try:
        img = Image.open(path if path and os.path.isfile(path) else PLACEHOLDER)
        img = img.copy(); img.thumbnail(size, Image.LANCZOS); return img
    except: return None


def resolve_photo(p):
    if not p: return PLACEHOLDER
    full = os.path.join(APP_DIR, p)
    return full if os.path.isfile(full) else PLACEHOLDER


class LoginWindow:
    def __init__(self, root, ok):
        self.root, self.ok = root, ok
        root.title("Пиксель - Вход"); root.configure(bg=BG); root.geometry("420x420"); root.resizable(False, False)
        try: root.iconbitmap(ICON)
        except: pass

        c = tk.Frame(root, bg=BG); c.place(relx=0.5, rely=0.5, anchor="center")
        lf = tk.Frame(c, bg=BG); lf.pack(pady=(0, 20))
        try:
            img = Image.open(LOGO).resize((180, 52)); self._li = ImageTk.PhotoImage(img)
            tk.Label(lf, image=self._li, bg=BG).pack(side="left")
        except:
            cv = tk.Canvas(lf, width=48, height=48, bg=ACC, highlightthickness=0); cv.pack(side="left")
            for i in range(2):
                for j in range(2): cv.create_rectangle(8+i*18, 8+j*18, 22+i*18, 22+j*18, fill=WHITE, outline="")

        f = tk.Frame(c, bg=BG); f.pack(fill="x", padx=40)
        tk.Label(f, text="Логин:", font=F_MAIN, bg=BG, anchor="w").pack(fill="x", pady=(10, 4))
        self.e_login = tk.Entry(f, font=F_MAIN, bg=WHITE); self.e_login.pack(fill="x", ipady=4)
        tk.Label(f, text="Пароль:", font=F_MAIN, bg=BG, anchor="w").pack(fill="x", pady=(14, 4))
        self.e_pwd = tk.Entry(f, font=F_MAIN, show="*", bg=WHITE); self.e_pwd.pack(fill="x", ipady=4)

        bf = tk.Frame(c, bg=BG); bf.pack(pady=(25, 0))
        tk.Button(bf, text="Войти", font=F_BOLD, bg=ACC_D, fg=WHITE, width=12, command=self._login).pack(pady=5)
        tk.Button(bf, text="Войти как гость", font=F_BOLD, bg=GUEST, fg=WHITE, width=18, command=lambda: ok({"id": None, "fio": "Гость", "role": "Гость"})).pack(pady=5)
        self.e_login.focus_set(); root.bind("<Return>", lambda e: self._login())

    def _login(self):
        l, p = self.e_login.get().strip(), self.e_pwd.get().strip()
        if not l or not p: messagebox.showwarning("Ошибка", "Введите логин и пароль"); return
        try: u = auth(l, p)
        except Exception as e: messagebox.showerror("Ошибка", str(e)); return
        if not u: messagebox.showerror("Ошибка", "Неверный логин или пароль"); return
        self.ok({"id": u["id"], "fio": u["full_name"], "role": u["name"]})


class ProductsWindow:
    def __init__(self, root, user, logout, open_edit, open_orders, app):
        self.root, self.user, self.logout, self.open_edit, self.open_orders, self.app = root, user, logout, open_edit, open_orders, app
        self.all_p, self.sel = [], None; self._imgs = []
        role = user["role"]; self.can = role in ("Менеджер", "Администратор"); self.is_admin = role == "Администратор"
        root.title("Пиксель - Каталог"); root.configure(bg=BG); root.geometry("1100x700")
        try: root.iconbitmap(ICON)
        except: pass
        self._header();
        if self.can: self._panel()
        self._content(); self._load()

    def _header(self):
        h = tk.Frame(self.root, bg=ACC, height=60); h.pack(fill="x"); h.pack_propagate(False)
        try:
            img = Image.open(LOGO).resize((160, 47)); self._li = ImageTk.PhotoImage(img)
            tk.Label(h, image=self._li, bg=ACC).pack(side="left", padx=10)
        except: tk.Label(h, text="Пиксель", font=F_TITLE, bg=ACC, fg=WHITE).pack(side="left", padx=10)
        tk.Label(h, text=self.user["fio"], font=F_BOLD, bg=ACC, fg=WHITE).pack(side="right", padx=15)
        tk.Button(h, text="Выйти", font=F_MAIN, bg=WHITE, fg=ACC_D, command=lambda: messagebox.askyesno("Выход", "Вернуться?") and self.logout()).pack(side="right", padx=5, pady=10)

    def _panel(self):
        p = tk.Frame(self.root, bg=BG); p.pack(fill="x", padx=10, pady=(8, 0))
        tk.Label(p, text="Поиск:", font=F_BOLD, bg=BG).pack(side="left", padx=(0, 5))
        self.sv = tk.StringVar(); tk.Entry(p, font=F_MAIN, textvariable=self.sv, width=28).pack(side="left", padx=(0, 15))
        self.sv.trace_add("write", lambda *_: self._apply())
        tk.Label(p, text="Сортировка:", font=F_BOLD, bg=BG).pack(side="left", padx=(0, 5))
        self.sort_v = tk.StringVar(value="Без сортировки")
        c = ttk.Combobox(p, textvariable=self.sort_v, state="readonly", width=22,
                         values=["Без сортировки", "Цена: по возрастанию", "Цена: по убыванию",
                                 "Количество: по возрастанию", "Количество: по убыванию"])
        c.pack(side="left", padx=(0, 15)); c.bind("<<ComboboxSelected>>", lambda e: self._apply())
        tk.Label(p, text="Скидка:", font=F_BOLD, bg=BG).pack(side="left", padx=(0, 5))
        self.disc_v = tk.StringVar(value="Все диапазоны")
        d = ttk.Combobox(p, textvariable=self.disc_v, state="readonly", width=16,
                         values=["Все диапазоны", "0–9,99%", "10–19,99%", "20% и более"])
        d.pack(side="left"); d.bind("<<ComboboxSelected>>", lambda e: self._apply())
        bf = tk.Frame(self.root, bg=BG); bf.pack(fill="x", padx=10, pady=(6, 8))
        tk.Button(bf, text="Заказы", font=F_BOLD, bg=ACC_D, fg=WHITE, command=self.open_orders).pack(side="left", padx=(0, 8))
        if self.is_admin:
            for t, cmd, col in [("Добавить товар", lambda: self.open_edit(None), ACC_D),
                                ("Редактировать", self._edit, ACC_D),
                                ("Удалить товар", self._delete, "#C0392B")]:
                tk.Button(bf, text=t, font=F_BOLD, bg=col, fg=WHITE, command=cmd).pack(side="left", padx=(0, 8))

    def _content(self):
        self.cv = tk.Canvas(self.root, bg=BG, highlightthickness=0)
        sb = tk.Scrollbar(self.root, orient="vertical", command=self.cv.yview)
        self.fr = tk.Frame(self.cv, bg=BG)
        self.fr.bind("<Configure>", lambda e: self.cv.configure(scrollregion=self.cv.bbox("all")))
        self.cw = self.cv.create_window((0, 0), window=self.fr, anchor="nw", width=1080)
        self.cv.bind("<Configure>", lambda e: self.cv.itemconfigure(self.cw, width=e.width))
        self.cv.configure(yscrollcommand=sb.set); self.cv.pack(side="left", fill="both", expand=True); sb.pack(side="right", fill="y")
        self.cv.bind_all("<MouseWheel>", lambda e: self.cv.yview_scroll(-1 * (e.delta // 120), "units"))

    def _load(self):
        try: self.all_p = get_products()
        except Exception as e: messagebox.showerror("Ошибка", str(e)); return
        self._apply()

    def _apply(self):
        ps = list(self.all_p)
        if self.can:
            q = self.sv.get().strip().lower()
            if q:
                ws = q.split()
                ps = [p for p in ps if all(w in " ".join(str(p.get(k, "")) for k in ("article","name","category","description","manufacturer","supplier")).lower() for w in ws)]
            d = self.disc_v.get()
            if d == "0–9,99%": ps = [p for p in ps if 0 <= float(p["discount"]) < 10]
            elif d == "10–19,99%": ps = [p for p in ps if 10 <= float(p["discount"]) < 20]
            elif d == "20% и более": ps = [p for p in ps if float(p["discount"]) >= 20]
            s = self.sort_v.get()
            if s == "Цена: по возрастанию": ps.sort(key=lambda p: float(p["price"]))
            elif s == "Цена: по убыванию": ps.sort(key=lambda p: float(p["price"]), reverse=True)
            elif s == "Количество: по возрастанию": ps.sort(key=lambda p: int(p["stock"]))
            elif s == "Количество: по убыванию": ps.sort(key=lambda p: int(p["stock"]), reverse=True)
        self._render(ps)

    def _render(self, ps):
        for w in self.fr.winfo_children(): w.destroy()
        self._imgs.clear(); self.sel = None
        if not ps: tk.Label(self.fr, text="Товары не найдены", font=F_TITLE, bg=BG).pack(pady=40); return
        for p in ps:
            c = self._card(p); c.pd = p

    def _card(self, p):
        stk, disc, prc = int(p["stock"]), float(p["discount"]), float(p["price"])
        final = prc * (1 - disc / 100)
        bg = NO_STOCK if stk == 0 else DISC_BG if disc > 20 else WHITE
        c = tk.Frame(self.fr, bg=bg, highlightbackground=ACC, highlightthickness=1, cursor="hand2")
        c.pack(fill="x", padx=10, pady=5); c.bind("<Button-1>", lambda e, x=c: self._sel(x))
        c.grid_columnconfigure(1, weight=1)
        pf = tk.Frame(c, bg=bg, width=220, height=170); pf.grid(row=0, column=0, padx=10, pady=10, sticky="n"); pf.grid_propagate(False)
        img = load_img(resolve_photo(p["photo"]), (PHOTO_W, PHOTO_H))
        if img:
            ti = ImageTk.PhotoImage(img); self._imgs.append(ti)
            tk.Label(pf, image=ti, bg=bg).place(relx=0.5, rely=0.5, anchor="center")
        info = tk.Frame(c, bg=bg); info.grid(row=0, column=1, padx=10, pady=10, sticky="nsew")
        tk.Label(info, text=p["name"], font=F_TITLE, bg=bg, anchor="w").pack(fill="x")
        tk.Label(info, text=f"[{p['category']}]", font=F_BOLD, bg=bg, fg=ACC_D, anchor="w").pack(fill="x")
        tk.Label(info, text=p["description"], font=F_MAIN, bg=bg, anchor="w", wraplength=500, justify="left").pack(fill="x", pady=4, anchor="w")
        tk.Label(info, text=f"Производитель: {p['manufacturer']}", font=F_MAIN, bg=bg, anchor="w").pack(fill="x")
        tk.Label(info, text=f"Поставщик: {p['supplier']}", font=F_MAIN, bg=bg, anchor="w").pack(fill="x")
        pf2 = tk.Frame(info, bg=bg); pf2.pack(fill="x", pady=4, anchor="w")
        if disc > 0:
            tk.Label(pf2, text=f"{prc:.2f} ₽", font=("Arial", 12, "overstrike"), bg=bg, fg=OLD_PRICE).pack(side="left")
            tk.Label(pf2, text=f"  {final:.2f} ₽", font=F_BOLD, bg=bg, fg=TXT).pack(side="left")
        else:
            tk.Label(pf2, text=f"{prc:.2f} ₽", font=F_BOLD, bg=bg, fg=TXT).pack(side="left")
        tk.Label(info, text=f"Ед. изм.: {p['unit']}   |   На складе: {stk}", font=F_MAIN, bg=bg, anchor="w").pack(fill="x")
        df = tk.Frame(c, bg=bg, width=120); df.grid(row=0, column=2, padx=10, pady=10, sticky="n"); df.grid_propagate(False)
        tk.Label(df, text="Скидка", font=F_MAIN, bg=bg).pack(pady=(10, 0))
        tk.Label(df, text=f"{disc:.2f}%", font=F_TITLE, bg=bg, fg=ACC_D if disc > 0 else TXT).pack()
        return c

    def _sel(self, c):
        for w in self.fr.winfo_children():
            if hasattr(w, "pd"): w.configure(highlightbackground=ACC, highlightthickness=1)
        c.configure(highlightbackground=ACC_D, highlightthickness=3); self.sel = c.pd

    def _edit(self):
        if not self.sel: messagebox.showwarning("Выбор", "Выберите товар"); return
        if self.app.edit_open: messagebox.showwarning("Окно", "Закройте окно редактирования"); return
        self.open_edit(self.sel["id"])

    def _delete(self):
        if not self.sel: messagebox.showwarning("Выбор", "Выберите товар"); return
        pid = self.sel["id"]
        r = query("SELECT COUNT(*) c FROM OrderItems WHERE product_id=?", (pid,))
        if r[0]["c"] > 0: messagebox.showerror("Ошибка", "Товар в заказе"); return
        if not messagebox.askyesno("Удалить", f"Удалить \"{self.sel['name']}\"?"): return
        try: query("DELETE FROM Products WHERE id=?", (pid,), fetch=False); self._load(); messagebox.showinfo("Готово", "Товар удалён")
        except Exception as e: messagebox.showerror("Ошибка", str(e))


class EditWindow:
    def __init__(self, parent, pid, on_close, app):
        self.parent, self.pid, self.on_close, self.app = parent, pid, on_close, app
        self.edit = pid is not None; self.photo_path = None; self.old_photo = None
        self.win = tk.Toplevel(parent)
        self.win.title("Пиксель - " + ("Редактирование" if self.edit else "Добавление")); self.win.configure(bg=BG)
        self.win.geometry("600x720"); self.win.resizable(False, False); self.win.grab_set()
        try: self.win.iconbitmap(ICON)
        except: pass
        self.win.protocol("WM_DELETE_WINDOW", self._close)
        self._build();
        if self.edit: self._load()

    def _build(self):
        c = tk.Frame(self.win, bg=BG); c.pack(fill="both", expand=True, padx=20, pady=15)
        self.vars = {}
        fields = [("id", "ID", True), ("article", "Артикул", self.edit), ("name", "Наименование", False),
                  ("description", "Описание", False), ("price", "Цена", False), ("stock", "Количество", False), ("discount", "Скидка", False)]
        for name, label, ro in fields:
            v = tk.StringVar(); self.vars[name] = v
            r = tk.Frame(c, bg=BG); r.pack(fill="x", pady=3)
            tk.Label(r, text=label + ":", font=F_MAIN, bg=BG, width=18, anchor="w").pack(side="left")
            e = tk.Entry(r, font=F_MAIN, textvariable=v, state="readonly" if ro else "normal", bg="#E8E8E8" if ro else WHITE)
            e.pack(side="left", fill="x", expand=True)
        self.combos = {}
        for name, label, tbl in [("category", "Категория", "Categories"), ("manufacturer", "Производитель", "Manufacturers"),
                                  ("supplier", "Поставщик", "Suppliers"), ("unit", "Ед. измерения", "Units")]:
            v = tk.StringVar(); self.vars[name] = v; self.combos[name] = get_refs(tbl)
            r = tk.Frame(c, bg=BG); r.pack(fill="x", pady=3)
            tk.Label(r, text=label + ":", font=F_MAIN, bg=BG, width=18, anchor="w").pack(side="left")
            cb = ttk.Combobox(r, textvariable=v, state="readonly", values=[x[1] for x in self.combos[name]])
            cb.pack(side="left", fill="x", expand=True)
        r = tk.Frame(c, bg=BG); r.pack(fill="x", pady=8)
        tk.Label(r, text="Фото:", font=F_MAIN, bg=BG, width=18, anchor="w").pack(side="left")
        bf = tk.Frame(r, bg=BG); bf.pack(side="left", fill="x", expand=True)
        tk.Button(bf, text="Выбрать фото", font=F_MAIN, bg=ACC_D, fg=WHITE, command=self._photo).pack(side="left", padx=5)
        self.plv = tk.StringVar(value="Не выбрано")
        tk.Label(bf, textvariable=self.plv, font=("Arial", 10), bg=BG, fg=ACC_D).pack(side="left", padx=10)
        self.prev = tk.Label(c, bg=BG); self.prev.pack(pady=5)
        br = tk.Frame(c, bg=BG); br.pack(fill="x", pady=(15, 0))
        tk.Button(br, text="Сохранить", font=F_BOLD, bg=ACC_D, fg=WHITE, command=self._save).pack(side="left", expand=True, padx=5)
        tk.Button(br, text="Отмена", font=F_BOLD, bg=GUEST, fg=WHITE, command=self._close).pack(side="left", expand=True, padx=5)

    def _load(self):
        p = query(f"""SELECT p.id, p.article, p.name, c.name category, c.id category_id, p.description, m.name manufacturer, m.id manufacturer_id,
            s.name supplier, s.id supplier_id, p.price, u.name unit, u.id unit_id, p.stock, p.discount, p.photo
            FROM Products p JOIN Categories c ON p.category_id=c.id JOIN Manufacturers m ON p.manufacturer_id=m.id
            JOIN Suppliers s ON p.supplier_id=s.id JOIN Units u ON p.unit_id=u.id WHERE p.id=?""", (self.pid,))
        if not p: messagebox.showerror("Ошибка", "Товар не найден"); self._close(); return
        p = p[0]
        for k in ("id", "article", "name", "description", "price", "stock", "discount"): self.vars[k].set(str(p[k]))
        for k in ("category", "manufacturer", "supplier", "unit"): self.vars[k].set(p[k])
        self.old_photo = p["photo"]
        if p["photo"]: self.plv.set(p["photo"]); self._show(resolve_photo(p["photo"]))

    def _photo(self):
        p = filedialog.askopenfilename(title="Фото", filetypes=[("Images", "*.png *.jpg *.jpeg *.bmp *.gif")])
        if p: self.photo_path = p; self.plv.set(os.path.basename(p)); self._show(p)

    def _show(self, path):
        img = load_img(path, (MAX_W, MAX_H))
        if img: ti = ImageTk.PhotoImage(img); self.prev.configure(image=ti); self.prev.image = ti
        else: self.prev.configure(image="")

    def _save(self):
        d = {}
        for k in ("article", "name", "description"): d[k] = self.vars[k].get().strip()
        try: d["price"] = float(self.vars["price"].get().strip().replace(",", "."))
        except: messagebox.showwarning("Ошибка", "Цена — число"); return
        try: d["stock"] = int(self.vars["stock"].get().strip())
        except: messagebox.showwarning("Ошибка", "Количество — целое"); return
        try: d["discount"] = float(self.vars["discount"].get().strip().replace(",", "."))
        except: messagebox.showwarning("Ошибка", "Скидка — число"); return
        if not d["article"] or not d["name"]: messagebox.showwarning("Ошибка", "Заполните обязательные поля"); return
        if d["price"] < 0 or d["stock"] < 0 or d["discount"] < 0 or d["discount"] > 100:
            messagebox.showwarning("Ошибка", "Неверные значения"); return
        if not self.edit:
            r = query("SELECT COUNT(*) c FROM Products WHERE article=?", (d["article"],))
            if r[0]["c"] > 0: messagebox.showerror("Ошибка", "Артикул занят"); return
        refs = {}
        for k in ("category", "manufacturer", "supplier", "unit"):
            v = self.vars[k].get().strip()
            found = next((x[0] for x in self.combos[k] if x[1] == v), None)
            if not found: messagebox.showwarning("Ошибка", f"Выберите {k}"); return
            refs[k + "_id"] = found
        photo = self.old_photo or ""
        if self.photo_path:
            try: photo = save_photo(self.photo_path, d["article"])
            except Exception as e: messagebox.showerror("Ошибка", str(e)); return
        try:
            if self.edit:
                query(f"""UPDATE Products SET name=?, category_id=?, description=?, manufacturer_id=?, supplier_id=?,
                    price=?, unit_id=?, stock=?, discount=?, photo=? WHERE id=?""",
                    (d["name"], refs["category_id"], d["description"], refs["manufacturer_id"], refs["supplier_id"],
                     d["price"], refs["unit_id"], d["stock"], d["discount"], photo, self.pid), fetch=False)
                if self.old_photo and self.old_photo != photo and self.old_photo != PLACEHOLDER:
                    r = query("SELECT COUNT(*) c FROM Products WHERE photo=? AND id!=?", (self.old_photo, self.pid))
                    if r[0]["c"] == 0:
                        old = os.path.join(APP_DIR, self.old_photo)
                        if os.path.isfile(old): os.remove(old)
            else:
                query("""INSERT INTO Products (article, name, category_id, description, manufacturer_id, supplier_id,
                    price, unit_id, stock, discount, photo) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                    (d["article"], d["name"], refs["category_id"], d["description"], refs["manufacturer_id"],
                     refs["supplier_id"], d["price"], refs["unit_id"], d["stock"], d["discount"], photo), fetch=False)
            messagebox.showinfo("Готово", "Сохранено"); self._close()
        except Exception as e: messagebox.showerror("Ошибка", str(e))

    def _close(self):
        self.app.edit_open = False; self.win.destroy(); self.on_close()


class OrdersWindow:
    def __init__(self, parent, user, on_close, open_edit, app):
        self.parent, self.user, self.on_close, self.open_edit, self.app = parent, user, on_close, open_edit, app
        self.all_o, self.sel = [], None
        role = user["role"]; self.is_admin = role == "Администратор"
        self.win = tk.Toplevel(parent)
        self.win.title("Пиксель - Заказы"); self.win.configure(bg=BG)
        self.win.geometry("900x600"); self.win.resizable(False, False); self.win.grab_set()
        try: self.win.iconbitmap(ICON)
        except: pass
        self.win.protocol("WM_DELETE_WINDOW", self._close)
        self._build(); self._load()

    def _build(self):
        h = tk.Frame(self.win, bg=ACC, height=60); h.pack(fill="x"); h.pack_propagate(False)
        tk.Label(h, text="Заказы", font=F_TITLE, bg=ACC, fg=WHITE).pack(side="left", padx=10)
        tk.Label(h, text=self.user["fio"], font=F_BOLD, bg=ACC, fg=WHITE).pack(side="right", padx=15)
        tk.Button(h, text="Закрыть", font=F_MAIN, bg=WHITE, fg=ACC_D, command=self._close).pack(side="right", padx=5, pady=10)
        if self.is_admin:
            bf = tk.Frame(self.win, bg=BG); bf.pack(fill="x", padx=10, pady=(6, 8))
            tk.Button(bf, text="Добавить заказ", font=F_BOLD, bg=ACC_D, fg=WHITE, command=lambda: self.open_edit(None)).pack(side="left", padx=(0, 8))
            tk.Button(bf, text="Редактировать", font=F_BOLD, bg=ACC_D, fg=WHITE, command=self._edit).pack(side="left", padx=(0, 8))
            tk.Button(bf, text="Удалить заказ", font=F_BOLD, bg="#C0392B", fg=WHITE, command=self._delete).pack(side="left", padx=(0, 8))
        cols = ("Артикул заказа", "Статус", "Адрес пункта выдачи", "Дата заказа", "Дата выдачи")
        self.tree = ttk.Treeview(self.win, columns=cols, show="headings", height=20)
        for c in cols: self.tree.heading(c, text=c); self.tree.column(c, width=150 if c != "Адрес пункта выдачи" else 250)
        self.tree.pack(fill="both", expand=True, padx=10, pady=5)
        self.tree.bind("<Button-1>", lambda e: self._sel())

    def _load(self):
        try: self.all_o = get_orders()
        except Exception as e: messagebox.showerror("Ошибка", str(e)); return
        self._render()

    def _render(self):
        for i in self.tree.get_children(): self.tree.delete(i)
        self.sel = None
        for o in self.all_o:
            self.tree.insert("", "end", values=(o["article"], o["status"], o["address"],
                                                o["order_date"].strftime("%Y-%m-%d") if o["order_date"] else "",
                                                o["delivery_date"].strftime("%Y-%m-%d") if o["delivery_date"] else ""),
                             iid=o["id"])

    def _sel(self):
        sel = self.tree.selection()
        if sel:
            oid = int(sel[0])
            self.sel = next((o for o in self.all_o if o["id"] == oid), None)

    def _edit(self):
        if not self.sel: messagebox.showwarning("Выбор", "Выберите заказ"); return
        if self.app.order_edit_open: messagebox.showwarning("Окно", "Закройте окно редактирования"); return
        self.open_edit(self.sel["id"])

    def _delete(self):
        if not self.sel: messagebox.showwarning("Выбор", "Выберите заказ"); return
        if not messagebox.askyesno("Удалить", f"Удалить заказ \"{self.sel['article']}\"?"): return
        try: query("DELETE FROM Orders WHERE id=?", (self.sel["id"],), fetch=False); self._load(); messagebox.showinfo("Готово", "Заказ удалён")
        except Exception as e: messagebox.showerror("Ошибка", str(e))

    def _close(self):
        self.app.order_edit_open = False; self.win.destroy(); self.on_close()


class OrderEditWindow:
    def __init__(self, parent, oid, on_close, app):
        self.parent, self.oid, self.on_close, self.app = parent, oid, on_close, app
        self.edit = oid is not None
        self.win = tk.Toplevel(parent)
        self.win.title("Пиксель - " + ("Редактирование заказа" if self.edit else "Добавление заказа"))
        self.win.configure(bg=BG); self.win.geometry("500x400"); self.win.resizable(False, False)
        self.win.grab_set()
        try: self.win.iconbitmap(ICON)
        except: pass
        self.win.protocol("WM_DELETE_WINDOW", self._close)
        self._build()
        if self.edit: self._load()

    def _build(self):
        c = tk.Frame(self.win, bg=BG); c.pack(fill="both", expand=True, padx=20, pady=15)
        self.article_var = tk.StringVar()
        r = tk.Frame(c, bg=BG); r.pack(fill="x", pady=5)
        tk.Label(r, text="Артикул заказа:", font=F_MAIN, bg=BG, width=18, anchor="w").pack(side="left")
        e = tk.Entry(r, font=F_MAIN, textvariable=self.article_var, state="readonly" if self.edit else "normal", bg="#E8E8E8" if self.edit else WHITE)
        e.pack(side="left", fill="x", expand=True)
        self.status_var = tk.StringVar()
        r = tk.Frame(c, bg=BG); r.pack(fill="x", pady=5)
        tk.Label(r, text="Статус:", font=F_MAIN, bg=BG, width=18, anchor="w").pack(side="left")
        self.status_combo = ttk.Combobox(r, textvariable=self.status_var, state="readonly")
        self.status_combo.pack(side="left", fill="x", expand=True)
        self.statuses = get_refs("OrderStatuses")
        self.status_combo["values"] = [x[1] for x in self.statuses]
        self.address_var = tk.StringVar()
        r = tk.Frame(c, bg=BG); r.pack(fill="x", pady=5)
        tk.Label(r, text="Адрес пункта выдачи:", font=F_MAIN, bg=BG, width=18, anchor="w").pack(side="left")
        self.address_combo = ttk.Combobox(r, textvariable=self.address_var, state="readonly")
        self.address_combo.pack(side="left", fill="x", expand=True)
        self.addresses = query("SELECT id, address FROM PickupPoints ORDER BY address")
        self.address_combo["values"] = [x[1] for x in self.addresses]
        self.order_date_var = tk.StringVar()
        r = tk.Frame(c, bg=BG); r.pack(fill="x", pady=5)
        tk.Label(r, text="Дата заказа (ГГГГ-ММ-ДД):", font=F_MAIN, bg=BG, width=18, anchor="w").pack(side="left")
        tk.Entry(r, font=F_MAIN, textvariable=self.order_date_var).pack(side="left", fill="x", expand=True)
        self.delivery_date_var = tk.StringVar()
        r = tk.Frame(c, bg=BG); r.pack(fill="x", pady=5)
        tk.Label(r, text="Дата выдачи (ГГГГ-ММ-ДД):", font=F_MAIN, bg=BG, width=18, anchor="w").pack(side="left")
        tk.Entry(r, font=F_MAIN, textvariable=self.delivery_date_var).pack(side="left", fill="x", expand=True)
        br = tk.Frame(c, bg=BG); br.pack(fill="x", pady=(20, 0))
        tk.Button(br, text="Сохранить", font=F_BOLD, bg=ACC_D, fg=WHITE, command=self._save).pack(side="left", expand=True, padx=5)
        tk.Button(br, text="Отмена", font=F_BOLD, bg=GUEST, fg=WHITE, command=self._close).pack(side="left", expand=True, padx=5)

    def _load(self):
        o = query("""SELECT o.id, o.article, os.name status, os.id status_id, pp.address, pp.id address_id,
            o.order_date, o.delivery_date
            FROM Orders o JOIN OrderStatuses os ON o.status_id=os.id JOIN PickupPoints pp ON o.pickup_point_id=pp.id
            WHERE o.id=?""", (self.oid,))
        if not o: messagebox.showerror("Ошибка", "Заказ не найден"); self._close(); return
        o = o[0]
        self.article_var.set(o["article"])
        self.status_var.set(o["status"])
        self.address_var.set(o["address"])
        self.order_date_var.set(o["order_date"].strftime("%Y-%m-%d") if o["order_date"] else "")
        self.delivery_date_var.set(o["delivery_date"].strftime("%Y-%m-%d") if o["delivery_date"] else "")

    def _save(self):
        article = self.article_var.get().strip()
        status = self.status_var.get().strip()
        address = self.address_var.get().strip()
        order_date_str = self.order_date_var.get().strip()
        delivery_date_str = self.delivery_date_var.get().strip()
        if not article or not status or not address or not order_date_str or not delivery_date_str:
            messagebox.showwarning("Ошибка", "Заполните все поля"); return
        try:
            order_date = datetime.strptime(order_date_str, "%Y-%m-%d").date()
            delivery_date = datetime.strptime(delivery_date_str, "%Y-%m-%d").date()
        except:
            messagebox.showwarning("Ошибка", "Неверный формат даты"); return
        if delivery_date < order_date:
            messagebox.showerror("Ошибка", "Дата выдачи не может предшествовать дате заказа"); return
        if not self.edit:
            r = query("SELECT COUNT(*) c FROM Orders WHERE article=?", (article,))
            if r[0]["c"] > 0: messagebox.showerror("Ошибка", "Артикул заказа занят"); return
        status_id = next((x[0] for x in self.statuses if x[1] == status), None)
        address_id = next((x[0] for x in self.addresses if x[1] == address), None)
        if not status_id or not address_id:
            messagebox.showwarning("Ошибка", "Выберите статус и адрес"); return
        try:
            if self.edit:
                query("""UPDATE Orders SET article=?, status_id=?, pickup_point_id=?, order_date=?, delivery_date=? WHERE id=?""",
                      (article, status_id, address_id, order_date, delivery_date, self.oid), fetch=False)
            else:
                query("""INSERT INTO Orders (article, status_id, pickup_point_id, order_date, delivery_date)
                    VALUES (?,?,?,?,?)""", (article, status_id, address_id, order_date, delivery_date), fetch=False)
            messagebox.showinfo("Готово", "Сохранено"); self._close()
        except Exception as e: messagebox.showerror("Ошибка", str(e))

    def _close(self):
        self.app.order_edit_open = False; self.win.destroy(); self.on_close()


class App:
    def __init__(self):
        self.root = tk.Tk(); self.root.title("Пиксель"); self.user = None
        self.edit_open = False; self.order_edit_open = False
        self._login()

    def _clear(self):
        try: self.root.unbind_all("<MouseWheel>")
        except: pass
        for w in self.root.winfo_children(): w.destroy()

    def _login(self):
        self._clear(); LoginWindow(self.root, self._ok)

    def _ok(self, u):
        self.user = u; self._clear(); ProductsWindow(self.root, u, self._login, self._edit, self._orders, self)

    def _edit(self, pid):
        self.edit_open = True; EditWindow(self.root, pid, self._edit_close, self)

    def _edit_close(self):
        self._clear(); ProductsWindow(self.root, self.user, self._login, self._edit, self._orders, self)

    def _orders(self):
        OrdersWindow(self.root, self.user, self._orders_close, self._order_edit, self)

    def _order_edit(self, oid):
        self.order_edit_open = True; OrderEditWindow(self.root, oid, self._order_edit_close, self)

    def _order_edit_close(self):
        OrdersWindow(self.root, self.user, self._orders_close, self._order_edit, self)

    def _orders_close(self):
        self._clear(); ProductsWindow(self.root, self.user, self._login, self._edit, self._orders, self)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    App().run()