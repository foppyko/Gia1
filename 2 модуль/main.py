import os
import tkinter as tk
from tkinter import messagebox
import pyodbc
from PIL import Image, ImageTk


CONN_STR = (
    "DRIVER={ODBC Driver 17 for SQL Server};"
    "SERVER=localhost\SQLEXPRESS;"
    "DATABASE=PixelDB;"
    "Trusted_Connection=yes;"
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

BG_MAIN = "#F5F6FA"
ACCENT = "#4A6A8A"
ACCENT_DARK = "#3B5A7A"
TEXT_COLOR = "#000000"
DISCOUNT_BG = "#D9EAD3"
NO_STOCK_BG = "#D9D9D9"
OLD_PRICE_COLOR = "#C00000"
WHITE = "#FFFFFF"
GUEST_BTN = "#8A8A8A"

FONT_MAIN = ("Arial", 12)
FONT_MAIN_BOLD = ("Arial", 12, "bold")
FONT_TITLE = ("Arial", 14, "bold")
FONT_LOGO = ("Arial", 20, "bold")

PHOTO_W = 200
PHOTO_H = 150

ICON_PATH = os.path.join(BASE_DIR, "icon.ico")
LOGO_PATH = os.path.join(BASE_DIR, "logo.png")
PLACEHOLDER_PATH = os.path.join(BASE_DIR, "picture.png")


def resolve_photo(rel_path):
    if not rel_path or str(rel_path).strip() == "":
        return PLACEHOLDER_PATH
    normalized = str(rel_path).replace("/", os.sep).replace("\\", os.sep)
    full = os.path.join(BASE_DIR, normalized)
    if os.path.isfile(full):
        return full
    return PLACEHOLDER_PATH


def load_image(path, size):
    try:
        img = Image.open(path)
        img.thumbnail(size)
        if img.size != size:
            canvas = Image.new("RGBA", size, (255, 255, 255, 0))
            x = (size[0] - img.size[0]) // 2
            y = (size[1] - img.size[1]) // 2
            canvas.paste(img, (x, y), img if img.mode == "RGBA" else None)
            return canvas
        return img
    except Exception:
        return None


def get_connection():
    return pyodbc.connect(CONN_STR)


def authenticate(login, password):
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            """SELECT u.id, u.full_name, r.name
               FROM Users u JOIN Roles r ON u.role_id = r.id
               WHERE u.login = ? AND u.password = ?""",
            (login, password)
        )
        row = cur.fetchone()
        return row if row else None
    finally:
        conn.close()


def get_products():
    conn = get_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            """SELECT p.id, p.article, p.name, c.name AS category,
                      p.description, m.name AS manufacturer,
                      s.name AS supplier, p.price, u.name AS unit,
                      p.stock, p.discount, p.photo
               FROM Products p
               JOIN Categories c ON p.category_id = c.id
               JOIN Manufacturers m ON p.manufacturer_id = m.id
               JOIN Suppliers s ON p.supplier_id = s.id
               JOIN Units u ON p.unit_id = u.id
               ORDER BY p.id"""
        )
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]
    finally:
        conn.close()


class LoginWindow:
    def __init__(self, root, on_success):
        self.root = root
        self.on_success = on_success

        self.root.title("Пиксель - Вход")
        self.root.configure(bg=BG_MAIN)
        self.root.geometry("420x460")
        self.root.resizable(False, False)

        try:
            self.root.iconbitmap(ICON_PATH)
        except Exception:
            pass

        container = tk.Frame(root, bg=BG_MAIN)
        container.place(relx=0.5, rely=0.5, anchor="center")

        logo_frame = tk.Frame(container, bg=BG_MAIN)
        logo_frame.pack(pady=(0, 20))

        try:
            img = Image.open(LOGO_PATH)
            img.thumbnail((240, 80))
            self._logo_img = ImageTk.PhotoImage(img)
            tk.Label(logo_frame, image=self._logo_img, bg=BG_MAIN).pack()
        except Exception:
            tk.Label(logo_frame, text="[логотип]", font=FONT_MAIN,
                     bg=BG_MAIN, fg=ACCENT).pack()

        form_frame = tk.Frame(container, bg=BG_MAIN)
        form_frame.pack(fill="x", padx=40)

        tk.Label(form_frame, text="Логин:", font=FONT_MAIN,
                 bg=BG_MAIN, fg=TEXT_COLOR, anchor="w").pack(fill="x", pady=(10, 4))
        self.entry_login = tk.Entry(form_frame, font=FONT_MAIN, bg=WHITE)
        self.entry_login.pack(fill="x", ipady=4)

        tk.Label(form_frame, text="Пароль:", font=FONT_MAIN,
                 bg=BG_MAIN, fg=TEXT_COLOR, anchor="w").pack(fill="x", pady=(14, 4))
        self.entry_password = tk.Entry(form_frame, font=FONT_MAIN,
                                       show="*", bg=WHITE)
        self.entry_password.pack(fill="x", ipady=4)

        btn_frame = tk.Frame(container, bg=BG_MAIN)
        btn_frame.pack(pady=(25, 0))

        tk.Button(btn_frame, text="Войти", font=FONT_MAIN_BOLD,
                  bg=ACCENT_DARK, fg=WHITE, activebackground=ACCENT,
                  width=12, command=self._login).pack(pady=5)

        tk.Button(btn_frame, text="Войти как гость", font=FONT_MAIN_BOLD,
                  bg=GUEST_BTN, fg=WHITE, activebackground="#6E6E6E",
                  width=18, command=self._guest).pack(pady=5)

        self.entry_login.focus_set()
        self.root.bind("<Return>", lambda e: self._login())

    def _login(self):
        login = self.entry_login.get().strip()
        password = self.entry_password.get().strip()
        if not login or not password:
            messagebox.showwarning("Ошибка", "Введите логин и пароль")
            return
        try:
            user = authenticate(login, password)
        except Exception as e:
            messagebox.showerror("Ошибка БД", f"Не удалось подключиться:\n{e}")
            return
        if not user:
            messagebox.showerror("Ошибка", "Неверный логин или пароль")
            return
        self.on_success({"id": user[0], "fio": user[1], "role": user[2]})

    def _guest(self):
        self.on_success({"id": None, "fio": "Гость", "role": "Гость"})


class ProductsWindow:
    def __init__(self, root, user, on_logout):
        self.root = root
        self.user = user
        self.on_logout = on_logout
        self.card_frames = []
        self._tk_images = []

        self.root.title("Пиксель - Каталог")
        self.root.configure(bg=BG_MAIN)
        self.root.geometry("1100x700")

        try:
            self.root.iconbitmap(ICON_PATH)
        except Exception:
            pass

        self._build_header()
        self._build_content()
        self._load_products()

    def _build_header(self):
        header = tk.Frame(self.root, bg=ACCENT, height=60)
        header.pack(fill="x")
        header.pack_propagate(False)

        logo_img = load_image(LOGO_PATH, (120, 45))
        if logo_img is not None:
            self._header_logo = ImageTk.PhotoImage(logo_img)
            tk.Label(header, image=self._header_logo, bg=ACCENT).pack(
                side="left", padx=10
            )
        else:
            tk.Label(header, text="Пиксель", font=FONT_TITLE,
                     bg=ACCENT, fg=WHITE).pack(side="left", padx=10)

        tk.Label(header, text=self.user["fio"], font=FONT_MAIN_BOLD,
                 bg=ACCENT, fg=WHITE).pack(side="right", padx=15)

        tk.Button(header, text="Выйти", font=FONT_MAIN,
                  bg=WHITE, fg=ACCENT_DARK,
                  command=self._logout).pack(side="right", padx=5, pady=10)

    def _logout(self):
        if messagebox.askyesno("Выход", "Вернуться на экран авторизации?"):
            self.on_logout()

    def _build_content(self):
        self.canvas = tk.Canvas(self.root, bg=BG_MAIN, highlightthickness=0)
        self.scrollbar = tk.Scrollbar(self.root, orient="vertical",
                                      command=self.canvas.yview)
        self.inner_frame = tk.Frame(self.canvas, bg=BG_MAIN)

        self.inner_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )
        self.canvas_window = self.canvas.create_window(
            (0, 0), window=self.inner_frame, anchor="nw", width=1080
        )
        self.canvas.bind(
            "<Configure>",
            lambda e: self.canvas.itemconfigure(self.canvas_window, width=e.width)
        )
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        self.canvas.bind_all(
            "<MouseWheel>",
            lambda e: self.canvas.yview_scroll(-1 * (e.delta // 120), "units")
        )

    def _load_products(self):
        for w in self.inner_frame.winfo_children():
            w.destroy()
        self.card_frames.clear()
        self._tk_images.clear()

        try:
            products = get_products()
        except Exception as e:
            messagebox.showerror("Ошибка БД", f"Не удалось загрузить товары:\n{e}")
            return

        if not products:
            tk.Label(self.inner_frame, text="Товары отсутствуют",
                     font=FONT_TITLE, bg=BG_MAIN).pack(pady=40)
            return

        for p in products:
            card = self._build_card(p)
            self.card_frames.append(card)

    def _build_card(self, p):
        stock = int(p["stock"])
        discount = float(p["discount"])
        price = float(p["price"])
        final_price = price * (1 - discount / 100)

        if stock == 0:
            bg = NO_STOCK_BG
        elif discount > 20:
            bg = DISCOUNT_BG
        else:
            bg = WHITE

        card = tk.Frame(self.inner_frame, bg=bg,
                        highlightbackground=ACCENT,
                        highlightthickness=1)
        card.pack(fill="x", padx=10, pady=5)

        card.grid_columnconfigure(1, weight=1)

        photo_frame = tk.Frame(card, bg=bg, width=220, height=170)
        photo_frame.grid(row=0, column=0, padx=10, pady=10, sticky="n")
        photo_frame.grid_propagate(False)

        photo_path = resolve_photo(p["photo"])
        img = load_image(photo_path, (PHOTO_W, PHOTO_H))
        if img is None:
            img = load_image(PLACEHOLDER_PATH, (PHOTO_W, PHOTO_H))
        if img is None:
            img = Image.new("RGB", (PHOTO_W, PHOTO_H), (200, 200, 200))

        tk_img = ImageTk.PhotoImage(img)
        self._tk_images.append(tk_img)
        tk.Label(photo_frame, image=tk_img, bg=bg).place(relx=0.5, rely=0.5, anchor="center")

        info = tk.Frame(card, bg=bg)
        info.grid(row=0, column=1, padx=10, pady=10, sticky="nsew")

        tk.Label(info, text=p["name"], font=FONT_TITLE,
                 bg=bg, anchor="w").pack(fill="x")
        tk.Label(info, text=f"[{p['category']}]", font=FONT_MAIN_BOLD,
                 bg=bg, fg=ACCENT_DARK, anchor="w").pack(fill="x")
        tk.Label(info, text=p["description"], font=FONT_MAIN,
                 bg=bg, anchor="w", wraplength=500, justify="left").pack(
            fill="x", pady=4, anchor="w")
        tk.Label(info, text=f"Производитель: {p['manufacturer']}",
                 font=FONT_MAIN, bg=bg, anchor="w").pack(fill="x")
        tk.Label(info, text=f"Поставщик: {p['supplier']}",
                 font=FONT_MAIN, bg=bg, anchor="w").pack(fill="x")

        price_frame = tk.Frame(info, bg=bg)
        price_frame.pack(fill="x", pady=4, anchor="w")

        if discount > 0:
            tk.Label(price_frame, text=f"{price:.2f} ₽",
                     font=("Arial", 12, "overstrike"),
                     bg=bg, fg=OLD_PRICE_COLOR).pack(side="left")
            tk.Label(price_frame, text=f"  {final_price:.2f} ₽",
                     font=FONT_MAIN_BOLD, bg=bg,
                     fg=TEXT_COLOR).pack(side="left")
        else:
            tk.Label(price_frame, text=f"{price:.2f} ₽",
                     font=FONT_MAIN_BOLD, bg=bg,
                     fg=TEXT_COLOR).pack(side="left")

        tk.Label(info, text=f"Ед. изм.: {p['unit']}   |   На складе: {stock}",
                 font=FONT_MAIN, bg=bg, anchor="w").pack(fill="x")

        discount_frame = tk.Frame(card, bg=bg, width=120)
        discount_frame.grid(row=0, column=2, padx=10, pady=10, sticky="n")
        discount_frame.grid_propagate(False)

        tk.Label(discount_frame, text="Скидка", font=FONT_MAIN,
                 bg=bg).pack(pady=(10, 0))
        tk.Label(discount_frame, text=f"{discount:.2f}%",
                 font=FONT_TITLE, bg=bg,
                 fg=ACCENT_DARK if discount > 0 else TEXT_COLOR).pack()

        return card


class App:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Пиксель")
        self.current_user = None
        self._show_login()

    def _clear(self):
        try:
            self.root.unbind_all("<MouseWheel>")
        except Exception:
            pass
        for w in self.root.winfo_children():
            w.destroy()

    def _show_login(self):
        self._clear()
        LoginWindow(self.root, on_success=self._on_login_success)

    def _on_login_success(self, user):
        self.current_user = user
        self._clear()
        ProductsWindow(self.root, user=user, on_logout=self._show_login)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    App().run()