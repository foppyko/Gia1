import os
import pandas as pd
import pyodbc

CONN_STR = (
    "DRIVER={ODBC Driver 17 for SQL Server};"
    "SERVER=localhost\SQLEXPRESS;"
    "DATABASE=PixelDB;"
    "Trusted_Connection=yes;"
)

TEMP_DIR = r"C:\Temp"


def get_connection():
    return pyodbc.connect(CONN_STR)


def get_or_create(cursor, table, value):
    cursor.execute(f"SELECT id FROM {table} WHERE name = ?", (value,))
    row = cursor.fetchone()
    if row:
        return row[0]
    cursor.execute(f"INSERT INTO {table} (name) OUTPUT INSERTED.id VALUES (?)", (value,))
    return cursor.fetchone()[0]


def get_or_create_pickup(cursor, address):
    cursor.execute("SELECT id FROM PickupPoints WHERE address = ?", (address,))
    row = cursor.fetchone()
    if row:
        return row[0]
    cursor.execute(
        "INSERT INTO PickupPoints (address) OUTPUT INSERTED.id VALUES (?)",
        (address,)
    )
    return cursor.fetchone()[0]


def import_users(cursor, df):
    print("Импорт пользователей...")
    for _, row in df.iterrows():
        role_id = get_or_create(cursor, "Roles", str(row["Роль"]).strip())
        cursor.execute(
            """INSERT INTO Users (full_name, role_id, login, password)
               VALUES (?, ?, ?, ?)""",
            (str(row["ФИО"]).strip(), role_id,
             str(row["Логин"]).strip(), str(row["Пароль"]).strip())
        )


def import_products(cursor, df):
    print("Импорт товаров...")
    for _, row in df.iterrows():
        cat_id = get_or_create(cursor, "Categories", str(row["Категория"]).strip())
        man_id = get_or_create(cursor, "Manufacturers", str(row["Производитель"]).strip())
        sup_id = get_or_create(cursor, "Suppliers", str(row["Поставщик"]).strip())
        unit_id = get_or_create(cursor, "Units", str(row["Единица измерения"]).strip())

        desc = row["Описание"]
        desc = None if pd.isna(desc) else str(desc).strip()

        photo = row["Фото"]
        photo = None if pd.isna(photo) or str(photo).strip() == "" else str(photo).strip()

        cursor.execute(
            """INSERT INTO Products
               (article, name, category_id, description, manufacturer_id,
                supplier_id, price, unit_id, stock, discount, photo)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (str(row["Артикул"]).strip(),
             str(row["Наименование"]).strip(),
             cat_id, desc, man_id, sup_id,
             float(row["Цена"]), unit_id,
             int(row["Количество на складе"]),
             float(row["Скидка, %"]),
             photo)
        )


def import_orders(cursor, df):
    print("Импорт заказов...")
    for _, row in df.iterrows():
        status_id = get_or_create(cursor, "OrderStatuses", str(row["Статус заказа"]).strip())
        pp_id = get_or_create_pickup(cursor, str(row["Адрес пункта выдачи"]).strip())

        order_date = pd.to_datetime(row["Дата заказа"]).date()
        delivery_date = pd.to_datetime(row["Дата выдачи"]).date()

        cursor.execute(
            """INSERT INTO Orders (article, status_id, pickup_point_id, order_date, delivery_date)
               VALUES (?, ?, ?, ?, ?)""",
            (str(row["Артикул заказа"]).strip(), status_id, pp_id,
             order_date, delivery_date)
        )


def import_order_items(cursor, df):
    print("Импорт позиций заказов...")
    for _, row in df.iterrows():
        order_art = str(row["Артикул заказа"]).strip()
        prod_art = str(row["Артикул товара"]).strip()

        cursor.execute("SELECT id FROM Orders WHERE article = ?", (order_art,))
        order_id = cursor.fetchone()[0]

        cursor.execute("SELECT id FROM Products WHERE article = ?", (prod_art,))
        product_id = cursor.fetchone()[0]

        cursor.execute(
            """INSERT INTO OrderItems (order_id, product_id, quantity)
               VALUES (?, ?, ?)""",
            (order_id, product_id, int(row["Количество"]))
        )


def main():
    conn = get_connection()
    cursor = conn.cursor()

    try:
        df_users = pd.read_excel(os.path.join(TEMP_DIR, "Users_import.xlsx"))
        df_products = pd.read_excel(os.path.join(TEMP_DIR, "Products_import.xlsx"))
        df_orders = pd.read_excel(os.path.join(TEMP_DIR, "Orders_import.xlsx"))
        df_items = pd.read_excel(os.path.join(TEMP_DIR, "Order_items_import.xlsx"))

        # Порядок важен из-за FK
        import_users(cursor, df_users)
        import_products(cursor, df_products)
        import_orders(cursor, df_orders)
        import_order_items(cursor, df_items)

        conn.commit()
        print("Импорт успешно завершён")
    except Exception as e:
        conn.rollback()
        print("Ошибка импорта:", e)
        raise
    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    main()