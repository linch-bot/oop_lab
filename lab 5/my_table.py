import tkinter as tk
from tkinter import ttk


class MyTable:
    """
    Немодальне вікно таблиці графічних об'єктів.
    Повністю незалежний модуль: взаємодія з клієнтом відбувається лише через callbacks.
    """

    def __init__(self, parent, on_select=None, on_delete=None, on_visibility_change=None):
        self.parent = parent
        self.on_select = on_select
        self.on_delete = on_delete
        self.on_visibility_change = on_visibility_change
        self._is_visible = False

        # створюю немодальне вікно (без grab_set) і спочатку приховую його
        self.window = tk.Toplevel(parent)
        self.window.title("Таблиця графічних об'єктів")
        self.window.geometry("480x320")
        self.window.protocol("WM_DELETE_WINDOW", self.hide)
        self.window.withdraw()

        self._build_ui()

    def _build_ui(self):
        # контейнер для таблиці та смуги прокрутки
        table_frame = tk.Frame(self.window)
        table_frame.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)

        columns = ("name", "x1", "y1", "x2", "y2")
        self.tree = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            selectmode="browse"
        )

        # заголовки та ширина стовпців (згідно з Таблицею 5.1)
        headers = {
            "name": ("Назва", 160, tk.W),
            "x1": ("x1", 65, tk.CENTER),
            "y1": ("y1", 65, tk.CENTER),
            "x2": ("x2", 65, tk.CENTER),
            "y2": ("y2", 65, tk.CENTER),
        }

        for col, (text, width, anchor) in headers.items():
            self.tree.heading(col, text=text)
            self.tree.column(col, width=width, anchor=anchor)

        scrollbar = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # прив'язка подій виділення рядка та натискання Delete / Escape
        self.tree.bind("<<TreeviewSelect>>", self._handle_select)
        self.tree.bind("<Delete>", self._handle_delete)
        self.tree.bind("<Escape>", self._handle_clear_selection)

        # панель кнопок знизу (для бонусів 1 і 2)
        btn_frame = tk.Frame(self.window)
        btn_frame.pack(fill=tk.X, padx=6, pady=(0, 6))

        btn_delete = tk.Button(
            btn_frame,
            text="Видалити обраний об'єкт",
            command=self._handle_delete
        )
        btn_delete.pack(side=tk.LEFT, padx=(0, 6))

        btn_deselect = tk.Button(
            btn_frame,
            text="Зняти виділення",
            command=self._handle_clear_selection
        )
        btn_deselect.pack(side=tk.LEFT)

    # --- керування видимістю вікна ---

    def show(self):
        if self.window and self.window.winfo_exists():
            self.window.deiconify()
            self.window.lift()
            self._is_visible = True
            if self.on_visibility_change:
                self.on_visibility_change(True)

    def hide(self):
        if self.window and self.window.winfo_exists():
            self.clear_selection()
            self.window.withdraw()
            self._is_visible = False
            if self.on_visibility_change:
                self.on_visibility_change(False)

    def toggle(self):
        if self._is_visible:
            self.hide()
        else:
            self.show()

    def is_visible(self):
        return self._is_visible

    def destroy(self):
        if self.window and self.window.winfo_exists():
            self.window.destroy()
            self._is_visible = False

    # --- операції з рядками таблиці ---

    def add_row(self, row_data):
        # row_data: (Назва, x1, y1, x2, y2)
        self.tree.insert("", tk.END, values=row_data)

    def remove_row(self, index):
        items = self.tree.get_children()
        if 0 <= index < len(items):
            self.tree.delete(items[index])

    def clear(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

    def set_rows(self, rows):
        self.clear()
        for row in rows:
            self.add_row(row)

    def clear_selection(self):
        selected = self.tree.selection()
        if selected:
            self.tree.selection_remove(selected)
        if self.on_select:
            self.on_select(None)

    # --- внутрішні обробники подій (сповіщають клієнта через callbacks) ---

    def _get_selected_index(self):
        selected = self.tree.selection()
        if not selected:
            return None
        return self.tree.index(selected[0])

    def _handle_select(self, event=None):
        if self.on_select:
            self.on_select(self._get_selected_index())

    def _handle_delete(self, event=None):
        index = self._get_selected_index()
        if index is not None and self.on_delete:
            self.on_delete(index)

    def _handle_clear_selection(self, event=None):
        self.clear_selection()