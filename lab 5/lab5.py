import tkinter as tk
from tkinter import messagebox, filedialog
import os
from editor import MyEditor
from my_table import MyTable


# клас для спливаючих підказок (Tooltips) 
class ToolTip:
    def __init__(self, widget, text="widget info"):
        self.widget = widget
        self.text = text
        self.widget.bind("<Enter>", self.enter)
        self.widget.bind("<Leave>", self.leave)
        self.tw = None

    def enter(self, event=None):
        x = self.widget.winfo_rootx() + 20
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 4
        self.tw = tk.Toplevel(self.widget)
        self.tw.wm_overrideredirect(True)
        self.tw.wm_geometry(f"+{x}+{y}")
        label = tk.Label(
            self.tw,
            text=self.text,
            justify="left",
            background="#ffffe0",
            relief="solid",
            borderwidth=1,
            font=("tahoma", "8", "normal"),
        )
        label.pack(ipadx=2, ipady=1)

    def leave(self, event=None):
        if self.tw:
            self.tw.destroy()
            self.tw = None


def main():
    root = tk.Tk()
    root.geometry("850x620")

    editor = None
    table = None
    table_visible_var = tk.BooleanVar(value=False)

    # Callback-функції для зв'язку між головним вікном, редактором і таблицею 

    def update_title(tool_name):
        root.title(f"Лабораторна робота №5 (Варіант 6) - Поточний інструмент: {tool_name}")

    def handle_shape_added(shape_data):
        if table:
            table.add_row(shape_data)

    def handle_shapes_changed(all_rows):
        if table:
            table.set_rows(all_rows)

    def handle_table_select(index):
        if editor:
            editor.select_shape(index)

    def handle_table_delete(index):
        if editor:
            editor.delete_shape(index)

    def handle_table_visibility(is_visible):
        table_visible_var.set(is_visible)

    def toggle_table_from_menu():
        if table_visible_var.get():
            table.show()
        else:
            table.hide()

    # операції з CSV-файлом (основна вимога + бонус 3)

    def save_csv():
        filepath = filedialog.asksaveasfilename(
            parent=root,
            title="Зберегти об'єкти у CSV",
            defaultextension=".csv",
            filetypes=[("CSV файли", "*.csv"), ("Усі файли", "*.*")],
        )
        if not filepath:
            return
        try:
            count = editor.save_to_csv(filepath)
            messagebox.showinfo("Збереження", f"Успішно збережено об'єктів: {count}")
        except OSError as e:
            messagebox.showerror("Помилка збереження", f"Не вдалося записати файл:\n{e}")

    def load_csv():
        filepath = filedialog.askopenfilename(
            parent=root,
            title="Відкрити файл об'єктів (CSV)",
            filetypes=[("CSV файли", "*.csv"), ("Усі файли", "*.*")],
        )
        if not filepath:
            return
        try:
            loaded, skipped = editor.load_from_csv(filepath)
            msg = f"Завантажено об'єктів: {loaded}"
            if skipped:
                msg += f"\nПропущено некоректних рядків: {skipped}"
            messagebox.showinfo("Завантаження", msg)
        except OSError as e:
            messagebox.showerror("Помилка відкриття", f"Не вдалося прочитати файл:\n{e}")

    # коректне закриття програми (автоматично закриває таблицю та знищує Singleton) 

    def on_closing():
        if table:
            table.destroy()
        MyEditor.destroy_instance()
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_closing)

    # завантаження 6 іконок для Toolbar

    current_dir = os.path.dirname(os.path.abspath(__file__))
    try:
        icon_dot = tk.PhotoImage(file=os.path.join(current_dir, "dot.png"))
        icon_line = tk.PhotoImage(file=os.path.join(current_dir, "line.png"))
        icon_rect = tk.PhotoImage(file=os.path.join(current_dir, "rect.png"))
        icon_ellipse = tk.PhotoImage(file=os.path.join(current_dir, "ellipse.png"))
        icon_line_circles = tk.PhotoImage(file=os.path.join(current_dir, "line_circles.png"))
        icon_cube = tk.PhotoImage(file=os.path.join(current_dir, "cube.png"))
    except tk.TclError as e:
        messagebox.showerror("Помилка іконок", f"Не знайдено файли картинок у папці проєкту:\n{e}")
        root.destroy()
        return

    # панель інструментів (Toolbar) 

    toolbar = tk.Frame(root, bd=1, relief=tk.RAISED)

    buttons_config = [
        (0, icon_dot, "Крапка"),
        (1, icon_line, "Лінія"),
        (2, icon_rect, "Прямокутник"),
        (3, icon_ellipse, "Еліпс"),
        (4, icon_line_circles, "Лінія з кружечками"),
        (5, icon_cube, "Каркас куба"),
    ]

    for tool_id, icon, tooltip_text in buttons_config:
        btn = tk.Button(
            toolbar,
            image=icon,
            relief=tk.FLAT,
            command=lambda tid=tool_id: editor.set_tool(tid),
        )
        btn.pack(side=tk.LEFT, padx=2, pady=2)
        ToolTip(btn, tooltip_text)

    toolbar.pack(side=tk.TOP, fill=tk.X)

    # полотно для малювання 

    canvas = tk.Canvas(root, bg="white")
    canvas.pack(fill=tk.BOTH, expand=True)

    # ініціалізація незалежного вікна таблиці та Singleton-редактора 

    table = MyTable(
        parent=root,
        on_select=handle_table_select,
        on_delete=handle_table_delete,
        on_visibility_change=handle_table_visibility,
    )

    editor = MyEditor.get_instance(
        canvas=canvas,
        on_tool_change=update_title,
        on_shape_added=handle_shape_added,
        on_shapes_changed=handle_shapes_changed,
    )

    # головне меню 

    menubar = tk.Menu(root)

    file_menu = tk.Menu(menubar, tearoff=0)
    file_menu.add_command(label="Відкрити (CSV)...", command=load_csv)
    file_menu.add_command(label="Зберегти (CSV)...", command=save_csv)
    file_menu.add_separator()
    file_menu.add_command(label="Очистити полотно", command=lambda: editor.clear_all())
    file_menu.add_separator()
    file_menu.add_command(label="Вихід", command=on_closing)
    menubar.add_cascade(label="Файл", menu=file_menu)

    objects_menu = tk.Menu(menubar, tearoff=0)
    for tool_id, _, label in buttons_config:
        objects_menu.add_command(label=label, command=lambda tid=tool_id: editor.set_tool(tid))
    menubar.add_cascade(label="Об'єкти", menu=objects_menu)

    table_menu = tk.Menu(menubar, tearoff=0)
    table_menu.add_checkbutton(
        label="Показати вікно таблиці",
        variable=table_visible_var,
        command=toggle_table_from_menu,
    )
    menubar.add_cascade(label="Таблиця", menu=table_menu)

    help_menu = tk.Menu(menubar, tearoff=0)
    help_menu.add_command(
        label="Про програму",
        command=lambda: messagebox.showinfo(
            "Довідка",
            "Лабораторна робота №5\nВиконала: Лінчевська Анастасія\nВаріант: 6 (Класичний Singleton)",
        ),
    )
    menubar.add_cascade(label="Довідка", menu=help_menu)

    root.config(menu=menubar)

    # зберігаю посилання на іконки від збирача сміття
    root.icons = [icon_dot, icon_line, icon_rect, icon_ellipse, icon_line_circles, icon_cube]

    root.mainloop()


if __name__ == "__main__":
    main()