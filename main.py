import flet as ft
import sqlite3
import re
import os
from datetime import datetime


def get_db_path() -> str:
    storage_dir = os.environ.get("FLET_APP_STORAGE_DATA") or os.path.dirname(os.path.abspath(__file__))
    os.makedirs(storage_dir, exist_ok=True)
    return os.path.join(storage_dir, "presupuesto_base_cero.db")


def pad_symmetric(horizontal: float = 0, vertical: float = 0):
    if hasattr(ft, "Padding") and hasattr(ft.Padding, "symmetric"):
        return ft.Padding.symmetric(horizontal=horizontal, vertical=vertical)
    return ft.padding.symmetric(horizontal=horizontal, vertical=vertical)


def pad_only(left: float = 0, top: float = 0, right: float = 0, bottom: float = 0):
    if hasattr(ft, "Padding") and hasattr(ft.Padding, "only"):
        return ft.Padding.only(left=left, top=top, right=right, bottom=bottom)
    return ft.padding.only(left=left, top=top, right=right, bottom=bottom)


def dd_option(key: str, text: str | None = None):
    if hasattr(ft, "DropdownOption"):
        return ft.DropdownOption(key=key, text=text or key)
    return ft.dropdown.Option(key, text or key)


def primary_button(text: str, on_click, bgcolor: str = "#10B981", icon=None):
    kwargs = {"on_click": on_click, "bgcolor": bgcolor, "color": "white"}
    if icon is not None:
        kwargs["icon"] = icon
    if hasattr(ft, "Button"):
        return ft.Button(text, **kwargs)
    return ft.ElevatedButton(text, **kwargs)


def secondary_button(text: str, on_click):
    if hasattr(ft, "OutlinedButton"):
        return ft.OutlinedButton(text, on_click=on_click)
    return ft.Button(text, on_click=on_click)


DB_NAME = get_db_path()


class BudgetDB:
    def __init__(self):
        self.conn = sqlite3.connect(DB_NAME, check_same_thread=False)
        self.create_tables()
        self.seed_initial_data()

    def create_tables(self):
        cur = self.conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS categories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                group_name TEXT NOT NULL,
                name TEXT NOT NULL,
                currency TEXT NOT NULL,
                planned REAL NOT NULL DEFAULT 0,
                assigned REAL NOT NULL DEFAULT 0
            )
        """)
        cur.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tx_type TEXT NOT NULL,
                category_id INTEGER,
                description TEXT NOT NULL,
                amount REAL NOT NULL,
                currency TEXT NOT NULL,
                payment_method TEXT NOT NULL,
                date TEXT NOT NULL,
                FOREIGN KEY (category_id) REFERENCES categories(id)
            )
        """)
        self.conn.commit()

    def seed_initial_data(self):
        cur = self.conn.cursor()
        cur.execute("SELECT value FROM settings WHERE key='seeded'")
        if cur.fetchone():
            return

        cur.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('exchange_rate', '456.0')")

        initial_categories = [
            ("1. Hogar y Servicios", "Agua", "CRC", 30000),
            ("1. Hogar y Servicios", "Luz", "CRC", 100000),
            ("1. Hogar y Servicios", "Internet Hogar", "CRC", 33000),
            ("1. Hogar y Servicios", "Empleada", "CRC", 200000),
            ("2. Hijos y Educación", "Mateo", "CRC", 171950),
            ("2. Hijos y Educación", "Marcelo", "CRC", 143309),
            ("2. Hijos y Educación", "Sofía", "CRC", 118140),
            ("2. Hijos y Educación", "Mariano", "CRC", 152000),
            ("2. Hijos y Educación", "Fut Marce", "CRC", 7000),
            ("2. Hijos y Educación", "Edu Extra", "CRC", 5000),
            ("3. Transporte y Vehículo", "Préstamo Carro", "USD", 300),
            ("3. Transporte y Vehículo", "Gasolina", "CRC", 80000),
            ("3. Transporte y Vehículo", "Seguro Vehículo", "CRC", 38000),
            ("4. Alimentación y Salud", "Comida / Súper", "CRC", 500000),
            ("4. Alimentación y Salud", "Salidas / Ocio", "CRC", 150000),
            ("4. Alimentación y Salud", "Alimento Perros", "CRC", 45000),
            ("4. Alimentación y Salud", "Dentista", "CRC", 38000),
            ("5. Telefonía y Digital", "Celular Sai", "CRC", 38000),
            ("5. Telefonía y Digital", "Celular Jean", "CRC", 30000),
            ("5. Telefonía y Digital", "Internet RX", "CRC", 2600),
            ("5. Telefonía y Digital", "Stream (Fondo Anual)", "CRC", 12871),
            ("5. Telefonía y Digital", "Google (Fondo Anual)", "CRC", 2167),
            ("5. Telefonía y Digital", "YouTube Premium", "USD", 9.17),
            ("5. Telefonía y Digital", "Norton (Fondo Anual)", "USD", 5.42),
            ("6. Ahorro y Metas", "Ahorro Familiar", "CRC", 60000),
            ("6. Ahorro y Metas", "Fondo Libre / Reparto", "CRC", 0),
        ]

        for grp, name, curr, planned in initial_categories:
            cur.execute(
                "INSERT INTO categories (group_name, name, currency, planned, assigned) VALUES (?, ?, ?, ?, ?)",
                (grp, name, curr, planned, 0.0)
            )

        cur.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('seeded', '1')")
        self.conn.commit()

    def get_ready_to_assign(self, currency: str):
        cur = self.conn.cursor()
        cur.execute("SELECT COALESCE(SUM(amount), 0) FROM transactions WHERE tx_type='INCOME' AND currency=?", (currency,))
        total_income = cur.fetchone()[0]
        cur.execute("SELECT COALESCE(SUM(assigned), 0) FROM categories WHERE currency=?", (currency,))
        total_assigned = cur.fetchone()[0]
        return total_income - total_assigned

    def get_categories_summary(self, currency: str):
        cur = self.conn.cursor()
        cur.execute("""
            SELECT c.id, c.group_name, c.name, c.planned, c.assigned,
                   COALESCE(SUM(t.amount), 0) as spent
            FROM categories c
            LEFT JOIN transactions t ON c.id = t.category_id AND t.tx_type = 'EXPENSE'
            WHERE c.currency = ?
            GROUP BY c.id
            ORDER BY c.group_name, c.id
        """, (currency,))
        return cur.fetchall()

    def add_income(self, description: str, amount: float, currency: str, method: str):
        cur = self.conn.cursor()
        date_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        cur.execute(
            "INSERT INTO transactions (tx_type, category_id, description, amount, currency, payment_method, date) VALUES ('INCOME', NULL, ?, ?, ?, ?, ?)",
            (description, amount, currency, method, date_str)
        )
        self.conn.commit()

    def add_expense(self, category_id: int, description: str, amount: float, currency: str, method: str):
        cur = self.conn.cursor()
        date_str = datetime.now().strftime("%Y-%m-%d %H:%M")
        cur.execute(
            "INSERT INTO transactions (tx_type, category_id, description, amount, currency, payment_method, date) VALUES ('EXPENSE', ?, ?, ?, ?, ?, ?)",
            (category_id, description, amount, currency, method, date_str)
        )
        self.conn.commit()

    def update_assigned(self, category_id: int, new_assigned: float):
        cur = self.conn.cursor()
        cur.execute("UPDATE categories SET assigned = ? WHERE id = ?", (new_assigned, category_id))
        self.conn.commit()

    def move_money(self, from_cat_id: int, to_cat_id: int, amount: float):
        cur = self.conn.cursor()
        cur.execute("UPDATE categories SET assigned = assigned - ? WHERE id = ?", (amount, from_cat_id))
        cur.execute("UPDATE categories SET assigned = assigned + ? WHERE id = ?", (amount, to_cat_id))
        self.conn.commit()

    def add_category(self, group_name: str, name: str, currency: str, planned: float):
        cur = self.conn.cursor()
        cur.execute(
            "INSERT INTO categories (group_name, name, currency, planned, assigned) VALUES (?, ?, ?, ?, 0)",
            (group_name, name, currency, planned)
        )
        self.conn.commit()

    def get_recent_transactions(self, limit=30):
        cur = self.conn.cursor()
        cur.execute("""
            SELECT t.id, t.tx_type, COALESCE(c.name, 'Ingreso Directo'), t.description,
                   t.amount, t.currency, t.payment_method, t.date
            FROM transactions t
            LEFT JOIN categories c ON t.category_id = c.id
            ORDER BY t.id DESC LIMIT ?
        """, (limit,))
        return cur.fetchall()

    def get_method_totals(self, currency: str):
        cur = self.conn.cursor()
        cur.execute("""
            SELECT payment_method, COALESCE(SUM(amount), 0)
            FROM transactions
            WHERE tx_type='EXPENSE' AND currency=?
            GROUP BY payment_method
        """, (currency,))
        return dict(cur.fetchall())


def parse_bank_notification(text: str):
    clean = text.strip()
    currency = "USD" if ("$" in clean or "USD" in clean.upper() or "DOLARES" in clean.upper()) else "CRC"

    upper = clean.upper()
    if "SINPE" in upper:
        method = "SINPE"
    elif any(k in upper for k in ["TARJETA", "CREDITO", "CRÉDITO", "COMPRA", "POS", "VISA", "MASTERCARD"]):
        method = "Tarjeta Crédito"
    else:
        method = "Efectivo"

    matches = re.findall(r'(?:CRC|USD|₡|\$)?\s*([0-9]{1,3}(?:,[0-9]{3})*(?:\.[0-9]{1,2})?|[0-9]+(?:\.[0-9]{1,2})?)', clean)
    amount = 0.0
    for m in matches:
        val = float(m.replace(",", ""))
        if val > amount:
            amount = val

    desc = "Movimiento bancario"
    comercio_match = re.search(r'(?:en|comercio|detalle|motivo)[:\s]+([A-Za-z0-9\s\.\-\_]{3,35})', clean, re.IGNORECASE)
    if comercio_match:
        desc = comercio_match.group(1).strip().title()
    elif len(clean) <= 45:
        desc = clean

    return amount, currency, method, desc


def fmt_money(amount: float, currency: str):
    symbol = "₡" if currency == "CRC" else "$"
    return f"{symbol}{amount:,.2f}"


def main(page: ft.Page):
    page.title = "Presupuesto Base Cero"
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = "#0F172A"
    page.padding = 0

    db = BudgetDB()
    state = {"currency": "CRC", "tab": 0}
    content_area = ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=12)

    def show_snack(msg: str, color="#10B981"):
        snack = ft.SnackBar(ft.Text(msg, color="white"), bgcolor=color)
        page.overlay.append(snack)
        snack.open = True
        page.update()

    def close_dlg(dlg):
        dlg.open = False
        page.update()

    def open_income_dialog(e=None):
        desc_field = ft.TextField(label="Origen (ej. Quincena Jean, Pensión)", value="Salario Quincena")
        amt_field = ft.TextField(label="Monto", keyboard_type=ft.KeyboardType.NUMBER)
        curr_dd = ft.Dropdown(
            label="Moneda",
            value=state["currency"],
            options=[dd_option("CRC", "Colones (₡)"), dd_option("USD", "Dólares ($)")]
        )

        def set_preset(d, a, c):
            desc_field.value = d
            amt_field.value = a
            curr_dd.value = c
            page.update()

        quick_btn_row = ft.Row(
            wrap=True,
            controls=[
                secondary_button("Jean Q1 (₡550k)", lambda _: set_preset("Salario Jean Q1", "550000", "CRC")),
                secondary_button("Jean Q2 (₡350k)", lambda _: set_preset("Salario Jean Q2", "350000", "CRC")),
                secondary_button("Saire Q (₡550k)", lambda _: set_preset("Salario Saire", "550000", "CRC")),
                secondary_button("Pensión ($1,100)", lambda _: set_preset("Pensión", "1100", "USD")),
            ]
        )

        def save_inc(ev):
            try:
                val = float(amt_field.value.replace(",", ""))
                if val <= 0:
                    return
                db.add_income(desc_field.value or "Ingreso", val, curr_dd.value, "Transferencia")
                dlg.open = False
                show_snack(f"Ingreso registrado: {fmt_money(val, curr_dd.value)}")
                refresh_ui()
            except Exception:
                show_snack("Ingresa un monto válido", "#EF4444")

        dlg = ft.AlertDialog(
            title=ft.Text("Registrar Entrada de Dinero"),
            content=ft.Column([quick_btn_row, desc_field, amt_field, curr_dd], tight=True, scroll=ft.ScrollMode.AUTO),
            actions=[
                secondary_button("Cancelar", lambda _: close_dlg(dlg)),
                primary_button("Guardar Ingreso", save_inc, bgcolor="#10B981"),
            ],
        )
        page.overlay.append(dlg)
        dlg.open = True
        page.update()

    def open_expense_dialog(e=None, prefill=None):
        curr = prefill["currency"] if prefill else state["currency"]
        cats = db.get_categories_summary(curr)
        if not cats:
            show_snack("Primero crea un sobre en esta moneda", "#F59E0B")
            return

        curr_dd = ft.Dropdown(
            label="Moneda",
            value=curr,
            options=[dd_option("CRC", "Colones (₡)"), dd_option("USD", "Dólares ($)")]
        )
        cat_dd = ft.Dropdown(
            label="Sobre / Categoría",
            value=str(cats[0][0]),
            options=[dd_option(str(c[0]), f"{c[2]} (Disp: {fmt_money(c[4]-c[5], curr)})") for c in cats]
        )

        def on_curr_change(ev):
            new_cats = db.get_categories_summary(curr_dd.value)
            cat_dd.options = [
                dd_option(str(c[0]), f"{c[2]} (Disp: {fmt_money(c[4]-c[5], curr_dd.value)})")
                for c in new_cats
            ]
            cat_dd.value = str(new_cats[0][0]) if new_cats else None
            page.update()

        curr_dd.on_change = on_curr_change

        method_dd = ft.Dropdown(
            label="Método de Pago",
            value=prefill["method"] if prefill else "Tarjeta Crédito",
            options=[
                dd_option("Tarjeta Crédito"),
                dd_option("SINPE"),
                dd_option("Efectivo"),
            ]
        )
        amt_field = ft.TextField(
            label="Monto Gastado",
            value=str(prefill["amount"]) if prefill and prefill["amount"] > 0 else "",
            keyboard_type=ft.KeyboardType.NUMBER
        )
        desc_field = ft.TextField(
            label="Descripción / Comercio",
            value=prefill["desc"] if prefill else ""
        )

        def save_exp(ev):
            try:
                val = float(amt_field.value.replace(",", ""))
                if val <= 0 or not cat_dd.value:
                    return
                db.add_expense(int(cat_dd.value), desc_field.value or "Gasto", val, curr_dd.value, method_dd.value)
                dlg.open = False
                show_snack(f"Gasto registrado ({method_dd.value}): {fmt_money(val, curr_dd.value)}")
                refresh_ui()
            except Exception:
                show_snack("Revisa el monto ingresado", "#EF4444")

        dlg = ft.AlertDialog(
            title=ft.Text("Registrar Gasto"),
            content=ft.Column([curr_dd, cat_dd, method_dd, amt_field, desc_field], tight=True, scroll=ft.ScrollMode.AUTO),
            actions=[
                secondary_button("Cancelar", lambda _: close_dlg(dlg)),
                primary_button("Registrar Gasto", save_exp, bgcolor="#EF4444"),
            ],
        )
        page.overlay.append(dlg)
        dlg.open = True
        page.update()

    def open_smart_paste_dialog(e=None):
        paste_field = ft.TextField(
            label="Pega aquí el SMS o correo del banco",
            multiline=True,
            min_lines=3,
            max_lines=5,
            hint_text="Ej: BAC Credomatic: Compra por CRC 24,500.00 en AUTOMERCADO con tarjeta..."
        )

        def process_paste(ev):
            if not paste_field.value:
                return
            amt, curr, method, desc = parse_bank_notification(paste_field.value)
            dlg.open = False
            page.update()
            open_expense_dialog(prefill={"amount": amt, "currency": curr, "method": method, "desc": desc})

        dlg = ft.AlertDialog(
            title=ft.Text("Pegar SMS / Correo Bancario"),
            content=ft.Column([
                ft.Text("Detecta automáticamente monto, moneda (₡/$), comercio y si fue Tarjeta o SINPE.", size=12, color="#94A3B8"),
                paste_field
            ], tight=True),
            actions=[
                secondary_button("Cancelar", lambda _: close_dlg(dlg)),
                primary_button("Analizar y Continuar", process_paste, bgcolor="#3B82F6"),
            ],
        )
        page.overlay.append(dlg)
        dlg.open = True
        page.update()

    def open_assign_dialog(cat_id: int, cat_name: str, currency: str, current_assigned: float, planned: float):
        ready = db.get_ready_to_assign(currency)
        amt_field = ft.TextField(
            label=f"Monto total asignado al sobre ({currency})",
            value=str(current_assigned),
            keyboard_type=ft.KeyboardType.NUMBER
        )

        def fill_planned(ev):
            amt_field.value = str(planned)
            page.update()

        def fill_all_ready(ev):
            amt_field.value = str(max(0.0, current_assigned + ready))
            page.update()

        def save_assign(ev):
            try:
                val = float(amt_field.value.replace(",", ""))
                if val < 0:
                    return
                db.update_assigned(cat_id, val)
                dlg.open = False
                show_snack(f"Asignado {fmt_money(val, currency)} a {cat_name}")
                refresh_ui()
            except Exception:
                show_snack("Monto inválido", "#EF4444")

        dlg = ft.AlertDialog(
            title=ft.Text(f"Asignar a: {cat_name}"),
            content=ft.Column([
                ft.Text(f"Por Asignar disponible: {fmt_money(ready, currency)}", color="#38BDF8", weight=ft.FontWeight.BOLD),
                ft.Text(f"Meta sugerida Excel: {fmt_money(planned, currency)}", size=12, color="#94A3B8"),
                ft.Row([
                    secondary_button("Usar Meta Excel", fill_planned),
                    secondary_button("Asignar Todo Disponible", fill_all_ready),
                ], wrap=True),
                amt_field
            ], tight=True),
            actions=[
                secondary_button("Cancelar", lambda _: close_dlg(dlg)),
                primary_button("Guardar", save_assign, bgcolor="#10B981"),
            ],
        )
        page.overlay.append(dlg)
        dlg.open = True
        page.update()

    def open_move_money_dialog(e=None):
        curr = state["currency"]
        cats = db.get_categories_summary(curr)
        if len(cats) < 2:
            return
        from_dd = ft.Dropdown(
            label="Sacar dinero de:",
            value=str(cats[0][0]),
            options=[dd_option(str(c[0]), f"{c[2]} (Disp: {fmt_money(c[4]-c[5], curr)})") for c in cats]
        )
        to_dd = ft.Dropdown(
            label="Mover dinero hacia:",
            value=str(cats[1][0]),
            options=[dd_option(str(c[0]), f"{c[2]} (Disp: {fmt_money(c[4]-c[5], curr)})") for c in cats]
        )
        amt_field = ft.TextField(label="Monto a trasladar", keyboard_type=ft.KeyboardType.NUMBER)

        def do_move(ev):
            try:
                val = float(amt_field.value.replace(",", ""))
                if val <= 0 or from_dd.value == to_dd.value:
                    return
                db.move_money(int(from_dd.value), int(to_dd.value), val)
                dlg.open = False
                show_snack(f"Trasladados {fmt_money(val, curr)} entre sobres")
                refresh_ui()
            except Exception:
                show_snack("Verifica los datos", "#EF4444")

        dlg = ft.AlertDialog(
            title=ft.Text(f"Mover Dinero entre Sobres ({curr})"),
            content=ft.Column([from_dd, to_dd, amt_field], tight=True),
            actions=[
                secondary_button("Cancelar", lambda _: close_dlg(dlg)),
                primary_button("Mover Saldo", do_move, bgcolor="#6366F1"),
            ],
        )
        page.overlay.append(dlg)
        dlg.open = True
        page.update()

    def open_new_category_dialog(e=None):
        grp_dd = ft.Dropdown(
            label="Bloque",
            value="4. Alimentación y Salud",
            options=[
                dd_option("1. Hogar y Servicios"),
                dd_option("2. Hijos y Educación"),
                dd_option("3. Transporte y Vehículo"),
                dd_option("4. Alimentación y Salud"),
                dd_option("5. Telefonía y Digital"),
                dd_option("6. Ahorro y Metas"),
            ]
        )
        name_field = ft.TextField(label="Nombre del Sobre (ej. Veterinaria, Ropa)")
        curr_dd = ft.Dropdown(
            label="Moneda",
            value=state["currency"],
            options=[dd_option("CRC", "Colones (₡)"), dd_option("USD", "Dólares ($)")]
        )
        plan_field = ft.TextField(label="Presupuesto Mensual Sugerido", value="0", keyboard_type=ft.KeyboardType.NUMBER)

        def save_cat(ev):
            try:
                if not name_field.value:
                    return
                val = float(plan_field.value.replace(",", "") or 0)
                db.add_category(grp_dd.value, name_field.value.strip(), curr_dd.value, val)
                dlg.open = False
                show_snack(f"Sobre '{name_field.value}' creado")
                refresh_ui()
            except Exception:
                show_snack("Error al crear sobre", "#EF4444")

        dlg = ft.AlertDialog(
            title=ft.Text("Nuevo Sobre / Categoría"),
            content=ft.Column([grp_dd, name_field, curr_dd, plan_field], tight=True),
            actions=[
                secondary_button("Cancelar", lambda _: close_dlg(dlg)),
                primary_button("Crear Sobre", save_cat, bgcolor="#10B981"),
            ],
        )
        page.overlay.append(dlg)
        dlg.open = True
        page.update()

    def build_currency_toggle(curr: str):
        return ft.Row(
            spacing=6,
            controls=[
                primary_button(
                    "₡ CRC",
                    lambda _: switch_currency("CRC"),
                    bgcolor="#0284C7" if curr == "CRC" else "#1E293B",
                ),
                primary_button(
                    "$ USD",
                    lambda _: switch_currency("USD"),
                    bgcolor="#0284C7" if curr == "USD" else "#1E293B",
                ),
            ],
        )

    def build_budget_view():
        curr = state["currency"]
        ready = db.get_ready_to_assign(curr)
        cats = db.get_categories_summary(curr)

        if abs(ready) < 0.01:
            banner_color = "#065F46"
            status_text = "¡Presupuesto Base Cero cuadrado! (₡0 / $0 sin asignar)"
        elif ready > 0:
            banner_color = "#1E3A8A"
            status_text = "Tienes dinero pendiente por asignar a tus sobres"
        else:
            banner_color = "#991B1B"
            status_text = "¡Asignaste más dinero del que has ingresado!"

        header_card = ft.Container(
            bgcolor=banner_color,
            border_radius=14,
            padding=16,
            content=ft.Column([
                ft.Row([
                    ft.Text("POR ASIGNAR (BASE CERO)", size=12, weight=ft.FontWeight.BOLD, color="#CBD5E1"),
                    build_currency_toggle(curr),
                ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                ft.Text(fmt_money(ready, curr), size=30, weight=ft.FontWeight.BOLD, color="white"),
                ft.Text(status_text, size=12, color="#E2E8F0"),
                ft.Row([
                    primary_button("+ Ingreso", open_income_dialog, bgcolor="#10B981"),
                    primary_button("Mover Sobres", open_move_money_dialog, bgcolor="#4F46E5"),
                    secondary_button("+ Sobre", open_new_category_dialog),
                ], wrap=True)
            ], spacing=8)
        )

        items = [header_card]

        current_group = None
        for cat_id, grp, name, planned, assigned, spent in cats:
            if grp != current_group:
                current_group = grp
                items.append(
                    ft.Container(
                        padding=pad_only(top=8, left=4),
                        content=ft.Text(grp, size=14, weight=ft.FontWeight.BOLD, color="#38BDF8")
                    )
                )

            available = assigned - spent
            progress = min(1.0, spent / assigned) if assigned > 0 else (1.0 if spent > 0 else 0.0)
            bar_color = "#EF4444" if available < 0 else ("#F59E0B" if progress > 0.85 else "#10B981")

            card = ft.Container(
                bgcolor="#1E293B",
                border_radius=12,
                padding=12,
                on_click=lambda e, cid=cat_id, cname=name, asg=assigned, pln=planned: open_assign_dialog(cid, cname, curr, asg, pln),
                content=ft.Column([
                    ft.Row([
                        ft.Text(name, size=15, weight=ft.FontWeight.W_600, color="white"),
                        ft.Container(
                            bgcolor="#0F172A",
                            border_radius=8,
                            padding=pad_symmetric(horizontal=8, vertical=4),
                            content=ft.Text(
                                f"Disp: {fmt_money(available, curr)}",
                                size=12,
                                weight=ft.FontWeight.BOLD,
                                color="#EF4444" if available < 0 else "#34D399"
                            )
                        )
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                    ft.ProgressBar(value=progress, color=bar_color, bgcolor="#334155", height=6),
                    ft.Row([
                        ft.Text(f"Asignado: {fmt_money(assigned, curr)} (Meta: {fmt_money(planned, curr)})", size=11, color="#94A3B8"),
                        ft.Text(f"Gastado: {fmt_money(spent, curr)}", size=11, color="#CBD5E1"),
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN)
                ], spacing=6)
            )
            items.append(card)

        return items

    def build_transactions_view():
        curr = state["currency"]
        method_totals = db.get_method_totals(curr)
        txs = db.get_recent_transactions(40)

        summary_cards = ft.Row([
            ft.Container(
                expand=True, bgcolor="#1E293B", border_radius=10, padding=10,
                content=ft.Column([
                    ft.Text("Tarjeta Crédito", size=11, color="#94A3B8"),
                    ft.Text(fmt_money(method_totals.get("Tarjeta Crédito", 0), curr), size=14, weight=ft.FontWeight.BOLD, color="#F472B6")
                ])
            ),
            ft.Container(
                expand=True, bgcolor="#1E293B", border_radius=10, padding=10,
                content=ft.Column([
                    ft.Text("SINPE Móvil", size=11, color="#94A3B8"),
                    ft.Text(fmt_money(method_totals.get("SINPE", 0), curr), size=14, weight=ft.FontWeight.BOLD, color="#38BDF8")
                ])
            ),
            ft.Container(
                expand=True, bgcolor="#1E293B", border_radius=10, padding=10,
                content=ft.Column([
                    ft.Text("Efectivo", size=11, color="#94A3B8"),
                    ft.Text(fmt_money(method_totals.get("Efectivo", 0), curr), size=14, weight=ft.FontWeight.BOLD, color="#34D399")
                ])
            ),
        ], spacing=8)

        items = [
            ft.Text(f"Gastos por Método de Pago ({curr})", size=16, weight=ft.FontWeight.BOLD, color="white"),
            summary_cards,
            ft.Row([
                primary_button("Pegar SMS / Correo", open_smart_paste_dialog, bgcolor="#3B82F6", icon=ft.Icons.CONTENT_PASTE),
                primary_button("+ Gasto Manual", open_expense_dialog, bgcolor="#EF4444", icon=ft.Icons.ADD),
            ], wrap=True),
            ft.Text("Últimos Movimientos", size=15, weight=ft.FontWeight.BOLD, color="#CBD5E1"),
        ]

        if not txs:
            items.append(ft.Text("Aún no hay movimientos registrados.", color="#64748B"))

        for tx_id, tx_type, cat_name, desc, amt, t_curr, method, dt in txs:
            is_inc = tx_type == "INCOME"
            items.append(
                ft.Container(
                    bgcolor="#1E293B",
                    border_radius=10,
                    padding=10,
                    content=ft.Row([
                        ft.Column([
                            ft.Text(desc, size=14, weight=ft.FontWeight.BOLD, color="white"),
                            ft.Text(f"{cat_name} • {method} • {dt}", size=11, color="#94A3B8"),
                        ], expand=True),
                        ft.Text(
                            f"{'+' if is_inc else '-'}{fmt_money(amt, t_curr)}",
                            size=14,
                            weight=ft.FontWeight.BOLD,
                            color="#10B981" if is_inc else "#F87171"
                        )
                    ])
                )
            )
        return items

    def switch_currency(new_curr: str):
        state["currency"] = new_curr
        refresh_ui()

    def on_nav_change(e):
        state["tab"] = e.control.selected_index
        refresh_ui()

    def refresh_ui():
        content_area.controls.clear()
        if state["tab"] == 0:
            content_area.controls.extend(build_budget_view())
        else:
            content_area.controls.extend(build_transactions_view())
        page.update()

    page.floating_action_button = ft.FloatingActionButton(
        icon=ft.Icons.ADD_CARD,
        bgcolor="#10B981",
        tooltip="Registrar gasto rápido",
        on_click=open_expense_dialog
    )

    page.navigation_bar = ft.NavigationBar(
        bgcolor="#1E293B",
        selected_index=0,
        on_change=on_nav_change,
        destinations=[
            ft.NavigationBarDestination(icon=ft.Icons.ACCOUNT_BALANCE_WALLET, label="Presupuesto"),
            ft.NavigationBarDestination(icon=ft.Icons.RECEIPT_LONG, label="Movimientos / SMS"),
        ]
    )

    page.add(
        ft.SafeArea(
            expand=True,
            content=ft.Container(
                padding=pad_symmetric(horizontal=14, vertical=10),
                content=content_area
            )
        )
    )

    refresh_ui()


if __name__ == "__main__":
    if hasattr(ft, "run"):
        ft.run(main)
    else:
        ft.app(target=main)
