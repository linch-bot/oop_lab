import csv
from shape import Dot, Line, Rectangle, Ellipse, LineWithCircles, Cube


class MyEditor:
    """
    Класична реалізація патерну Singleton (для парного варіанта 6).
    Єдиний екземпляр створюється та повертається через метод get_instance().
    """

    __instance = None
    __allow_init = False

    def __init__(self, canvas, on_tool_change=None, on_shape_added=None, on_shapes_changed=None):
        if not MyEditor.__allow_init:
            raise RuntimeError(
                "Пряме створення MyEditor заборонено! Використовуйте MyEditor.get_instance()."
            )

        self.canvas = canvas
        self.shapes = []
        self.max_shapes = 107
        self.selected_index = None

        # Callback-функції для зв'язку з головним вікном і таблицею (патерн Observer)
        self.on_tool_change = on_tool_change
        self.on_shape_added = on_shape_added
        self.on_shapes_changed = on_shapes_changed

        self.is_drawing = False
        self.start_x = 0
        self.start_y = 0
        self.current_shape = None

        # реєстр фігур: нові типи можна додавати без переписування методів редактора
        self.tools = {}
        self.shape_classes_by_name = {}
        for tool_id, shape_cls in enumerate((Dot, Line, Rectangle, Ellipse, LineWithCircles, Cube)):
            self.register_tool(tool_id, shape_cls)

        self.current_tool = 2
        self.current_shape_class = self.tools[self.current_tool]

        # прив'язка подій миші
        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)

        self.set_tool(self.current_tool)

    @classmethod
    def get_instance(cls, canvas=None, on_tool_change=None, on_shape_added=None, on_shapes_changed=None):
        if cls.__instance is None:
            if canvas is None:
                raise ValueError("Для першої ініціалізації MyEditor потрібно передати canvas.")
            cls.__allow_init = True
            try:
                cls.__instance = cls(canvas, on_tool_change, on_shape_added, on_shapes_changed)
            finally:
                cls.__allow_init = False
        return cls.__instance

    @classmethod
    def destroy_instance(cls):
        if cls.__instance is not None:
            cls.__instance.shapes.clear()
            cls.__instance = None
            print("Екземпляр Singleton MyEditor знищено.")

    def register_tool(self, tool_id, shape_cls):
        """реєструє новий клас фігури в редакторі та в мапі для завантаження з CSV."""
        self.tools[tool_id] = shape_cls
        self.shape_classes_by_name[shape_cls.name] = shape_cls

    def set_tool(self, tool_id):
        if tool_id in self.tools:
            self.current_tool = tool_id
            self.current_shape_class = self.tools[tool_id]
            if self.on_tool_change:
                self.on_tool_change(self.current_shape_class.name)

    # --- обробка подій миші ---

    def on_press(self, event):
        if len(self.shapes) >= self.max_shapes:
            print(f"Досягнуто ліміт об'єктів ({self.max_shapes})!")
            return

        self.is_drawing = True
        self.start_x = event.x
        self.start_y = event.y
        self.current_shape = self.current_shape_class(event.x, event.y, event.x, event.y)

    def on_drag(self, event):
        if not self.is_drawing or not self.current_shape:
            return

        self.canvas.delete("rubber")
        self.current_shape.draw_rubber_band(self.canvas, event.x, event.y)

    def on_release(self, event):
        if not self.is_drawing or not self.current_shape:
            return

        self.canvas.delete("rubber")
        self.is_drawing = False

        self.current_shape.x2 = event.x
        self.current_shape.y2 = event.y
        self.current_shape.draw(self.canvas)

        self.shapes.append(self.current_shape)
        if self.on_shape_added:
            self.on_shape_added(self.current_shape.get_data())

        self.current_shape = None

    # --- перемалювання, виділення (Бонус 1) та видалення (Бонус 2) ---

    def redraw(self):
        self.canvas.delete("all")
        for idx, shape in enumerate(self.shapes):
            shape.draw(self.canvas, is_selected=(idx == self.selected_index))

    def select_shape(self, index):
        if index is not None and 0 <= index < len(self.shapes):
            self.selected_index = index
        else:
            self.selected_index = None
        self.redraw()

    def delete_shape(self, index):
        if index is not None and 0 <= index < len(self.shapes):
            self.shapes.pop(index)
            self.selected_index = None
            self.redraw()
            if self.on_shapes_changed:
                self.on_shapes_changed(self.get_all_shapes_data())
            return True
        return False

    def clear_all(self):
        self.shapes.clear()
        self.selected_index = None
        self.redraw()
        if self.on_shapes_changed:
            self.on_shapes_changed([])

    def get_all_shapes_data(self):
        return [shape.get_data() for shape in self.shapes]

    # --- збереження та завантаження CSV (Основна вимога + Бонус 3) ---

    def save_to_csv(self, filepath):
        with open(filepath, mode="w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["Назва", "x1", "y1", "x2", "y2"])
            for shape in self.shapes:
                writer.writerow(shape.get_data())
        return len(self.shapes)

    def load_from_csv(self, filepath):
        loaded_shapes = []
        skipped = 0

        with open(filepath, mode="r", encoding="utf-8-sig", newline="") as f:
            sample = f.read(1024)
            f.seek(0)
            delimiter = ";" if sample.count(";") > sample.count(",") else ","
            reader = csv.reader(f, delimiter=delimiter)

            for row in reader:
                if not row or len(row) < 5:
                    continue
                name = row[0].strip()
                # пропускаємо рядок заголовків
                if name == "Назва":
                    continue

                shape_cls = self.shape_classes_by_name.get(name)
                if shape_cls is None or len(loaded_shapes) >= self.max_shapes:
                    skipped += 1
                    continue

                try:
                    x1, y1, x2, y2 = int(row[1]), int(row[2]), int(row[3]), int(row[4])
                except ValueError:
                    skipped += 1
                    continue

                loaded_shapes.append(shape_cls(x1, y1, x2, y2))

        self.shapes = loaded_shapes
        self.selected_index = None
        self.redraw()
        if self.on_shapes_changed:
            self.on_shapes_changed(self.get_all_shapes_data())

        return len(loaded_shapes), skipped