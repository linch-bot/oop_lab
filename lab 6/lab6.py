import json
import os
import socket
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk

HOST = "127.0.0.1"
OBJECT2_PORT = 50002
OBJECT3_PORT = 50003


def send_message(port, payload, timeout=10.0):
    """Надсилає JSON-повідомлення на локальний порт та повертає JSON-відповідь."""
    with socket.create_connection((HOST, port), timeout=timeout) as sock:
        sock.settimeout(timeout)
        data = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
        sock.sendall(data)

        buffer = bytearray()
        while True:
            chunk = sock.recv(4096)
            if not chunk:
                break
            buffer.extend(chunk)
            if b"\n" in chunk:
                break

    if not buffer:
        return None
    line = buffer.split(b"\n", 1)[0].decode("utf-8").strip()
    return json.loads(line) if line else None


class ParamsDialog(tk.Toplevel):
    """Модальне діалогове вікно введення параметрів n, Min, Max (Варіант 2)."""

    def __init__(self, parent, default_n=20, default_min=-50.0, default_max=50.0):
        super().__init__(parent)
        self.title("Введення параметрів (Варіант 2)")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()

        self.result = None

        frame = tk.Frame(self, padx=16, pady=12)
        frame.pack(fill=tk.BOTH, expand=True)

        tk.Label(frame, text="Кількість елементів (n):").grid(row=0, column=0, sticky="w", pady=4)
        self.entry_n = tk.Entry(frame, width=18)
        self.entry_n.insert(0, str(default_n))
        self.entry_n.grid(row=0, column=1, padx=(10, 0), pady=4)

        tk.Label(frame, text="Мінімум (Min):").grid(row=1, column=0, sticky="w", pady=4)
        self.entry_min = tk.Entry(frame, width=18)
        self.entry_min.insert(0, str(default_min))
        self.entry_min.grid(row=1, column=1, padx=(10, 0), pady=4)

        tk.Label(frame, text="Максимум (Max):").grid(row=2, column=0, sticky="w", pady=4)
        self.entry_max = tk.Entry(frame, width=18)
        self.entry_max.insert(0, str(default_max))
        self.entry_max.grid(row=2, column=1, padx=(10, 0), pady=4)

        btn_frame = tk.Frame(frame)
        btn_frame.grid(row=3, column=0, columnspan=2, pady=(12, 0))

        btn_ok = tk.Button(btn_frame, text="Виконати", width=12, command=self._on_ok)
        btn_ok.pack(side=tk.LEFT, padx=(0, 8))

        btn_cancel = tk.Button(btn_frame, text="Скасувати", width=12, command=self.destroy)
        btn_cancel.pack(side=tk.LEFT)

        self.bind("<Return>", lambda e: self._on_ok())
        self.bind("<Escape>", lambda e: self.destroy())
        self.entry_n.focus_set()

        # Центруємо діалог відносно головного вікна Lab6
        self.update_idletasks()
        px = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_width()) // 2
        py = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_height()) // 2
        self.geometry(f"+{max(0, px)}+{max(0, py)}")

        parent.wait_window(self)

    def _on_ok(self):
        try:
            n = int(self.entry_n.get().strip())
            min_val = float(self.entry_min.get().strip().replace(",", "."))
            max_val = float(self.entry_max.get().strip().replace(",", "."))
        except ValueError:
            messagebox.showerror("Помилка вводу", "Введіть коректні числа (n — ціле, Min/Max — дійсні).", parent=self)
            return

        if n < 1 or n > 5000:
            messagebox.showerror("Помилка вводу", "Параметр n повинен бути в межах від 1 до 5000.", parent=self)
            return

        if min_val > max_val:
            messagebox.showerror("Помилка вводу", "Значення Min не може перевищувати Max.", parent=self)
            return

        self.result = (n, min_val, max_val)
        self.destroy()


class Lab6ManagerApp:
    """
    Головна програма-менеджер Lab6 (Варіант 2, №6 у журналі):
    - приймає параметри n, Min, Max через діалогове вікно;
    - автоматично знаходить або запускає незалежні програми Object2 та Object3;
    - координує послідовний обмін повідомленнями;
    - залишається активною для повторних запусків;
    - при завершенні автоматично закриває Object2 та Object3.
    """

    def __init__(self, root):
        self.root = root
        self.pid = os.getpid()
        self.base_dir = os.path.dirname(os.path.abspath(__file__))
        self.spawned_processes = []
        self.is_busy = False
        self.last_params = (20, -50.0, 50.0)

        self.root.title(f"Lab6 — Менеджер системи (PID: {self.pid})")
        self._position_window()
        self._build_menu()
        self._build_ui()

        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        self._log("Програму Lab6 запущено. Оберіть «Робота → Виконати...» у меню.")

    def _position_window(self):
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        margin = 20
        top_y = 50
        w1 = min(380, int(sw * 0.27))
        h_win = min(500, int(sh * 0.70))
        self.root.geometry(f"{w1}x{h_win}+{margin}+{top_y}")

    def _build_menu(self):
        menubar = tk.Menu(self.root)

        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="Виконати завдання...", command=self.open_params_dialog)
        file_menu.add_separator()
        file_menu.add_command(label="Вихід", command=self.on_closing)
        menubar.add_cascade(label="Файл", menu=file_menu)

        work_menu = tk.Menu(menubar, tearoff=0)
        work_menu.add_command(label="Ввести параметри (n, Min, Max)...", command=self.open_params_dialog)
        menubar.add_cascade(label="Робота", menu=work_menu)

        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(
            label="Про програму",
            command=lambda: messagebox.showinfo(
                "Довідка",
                "Лабораторна робота №6\n"
                "Виконала: Лінчевська Анастасія\n"
                "Номер у журналі: 6 → Варіант 2 (6 mod 4 = 2)\n"
                "Три незалежні програми: Lab6, Object2, Object3",
            ),
        )
        menubar.add_cascade(label="Довідка", menu=help_menu)

        self.root.config(menu=menubar)

    def _build_ui(self):
        top = tk.Frame(self.root, padx=10, pady=8)
        top.pack(fill=tk.X)

        tk.Label(
            top,
            text="Менеджер системи об'єктів (Варіант 2)",
            font=("Segoe UI", 10, "bold"),
            anchor="w",
        ).pack(fill=tk.X)

        self.state_label = tk.Label(
            top,
            text=f"Стан: IDLE | PID: {self.pid}",
            font=("Segoe UI", 9),
            fg="#1f4e79",
            anchor="w",
        )
        self.state_label.pack(fill=tk.X, pady=(3, 0))

        tk.Label(
            top,
            text="Журнал обміну повідомленнями:",
            font=("Segoe UI", 9, "bold"),
            anchor="w",
        ).pack(fill=tk.X, pady=(10, 2))

        log_frame = tk.Frame(self.root)
        log_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))

        self.log_text = tk.Text(log_frame, state=tk.DISABLED, wrap=tk.WORD, font=("Consolas", 9))
        scroll = ttk.Scrollbar(log_frame, orient=tk.VERTICAL, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scroll.set)

        self.log_text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)

    def _set_state(self, state_name):
        self.state_label.config(text=f"Стан: {state_name} | PID: {self.pid}")

    def _log(self, text):
        timestamp = time.strftime("%H:%M:%S")
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, f"[{timestamp}] {text}\n")
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)

    def open_params_dialog(self):
        if self.is_busy:
            messagebox.showinfo("Виконання", "Система зараз виконує попередній запит. Зачекайте.")
            return

        dialog = ParamsDialog(self.root, *self.last_params)
        if dialog.result is None:
            return

        self.last_params = dialog.result
        n, min_val, max_val = dialog.result
        self.is_busy = True
        self._set_state("RUNNING")
        self._log(f"--- Новий сеанс: n={n}, Min={min_val}, Max={max_val} ---")

        worker = threading.Thread(
            target=self._run_workflow,
            args=(n, min_val, max_val),
            daemon=True,
        )
        worker.start()

    def _ensure_component(self, name, filename, port):
        """Перевіряє, чи компонент уже запущений; якщо ні — запускає як окремий процес."""
        try:
            resp = send_message(port, {"type": "PING"}, timeout=0.4)
            if resp and resp.get("type") == "PONG":
                self.root.after(
                    0,
                    lambda: self._log(
                        f"{name} вже працює (PID: {resp.get('pid')}) — повторний запуск не потрібен."
                    ),
                )
                return True
        except OSError:
            pass

        script_path = os.path.join(self.base_dir, filename)
        if not os.path.exists(script_path):
            raise FileNotFoundError(f"Не знайдено файл програми: {script_path}")

        self.root.after(0, lambda: self._log(f"Запуск незалежної програми {name} ({filename})..."))
        proc = subprocess.Popen([sys.executable, script_path], cwd=self.base_dir)
        self.spawned_processes.append(proc)

        # очікуємо готовності сервера компонента
        deadline = time.time() + 8.0
        while time.time() < deadline:
            time.sleep(0.15)
            try:
                resp = send_message(port, {"type": "PING"}, timeout=0.4)
                if resp and resp.get("type") == "PONG":
                    self.root.after(
                        0,
                        lambda pid=resp.get("pid"): self._log(f"{name} готовий до роботи (PID: {pid})."),
                    )
                    return True
            except OSError:
                continue

        raise TimeoutError(f"Програма {name} не відповіла на запит PING.")

    def _run_workflow(self, n, min_val, max_val):
        try:
            # Етап 1: знайти або запустити Object2
            self.root.after(0, lambda: self._set_state("CONNECTING_OBJECT2"))
            self._ensure_component("Object2", "object2.py", OBJECT2_PORT)

            # Етап 2: надіслати параметри в Object2 та дочекатися запису в буфер обміну
            self.root.after(0, lambda: self._set_state("WAITING_OBJECT2"))
            self.root.after(
                0,
                lambda: self._log(f"Lab6 → Object2: GENERATE (n={n}, min={min_val}, max={max_val})"),
            )
            resp2 = send_message(
                OBJECT2_PORT,
                {"type": "GENERATE", "n": n, "min": min_val, "max": max_val},
                timeout=15.0,
            )
            if not resp2 or resp2.get("status") != "ok":
                raise RuntimeError(f"Помилка Object2: {resp2}")

            self.root.after(
                0,
                lambda c=resp2.get("count"): self._log(
                    f"Object2 → Lab6: OBJECT2_DONE (згенеровано {c} чисел, записано в буфер обміну)."
                ),
            )

            # Етап 3: знайти або запустити Object3
            self.root.after(0, lambda: self._set_state("CONNECTING_OBJECT3"))
            self._ensure_component("Object3", "object3.py", OBJECT3_PORT)

            # Етап 4: надіслати команду сортування з буфера обміну в Object3
            self.root.after(0, lambda: self._set_state("WAITING_OBJECT3"))
            self.root.after(0, lambda: self._log("Lab6 → Object3: SORT_FROM_CLIPBOARD"))
            resp3 = send_message(OBJECT3_PORT, {"type": "SORT_FROM_CLIPBOARD"}, timeout=15.0)
            if not resp3 or resp3.get("status") != "ok":
                raise RuntimeError(f"Помилка Object3: {resp3}")

            self.root.after(
                0,
                lambda c=resp3.get("count"): self._log(
                    f"Object3 → Lab6: OBJECT3_DONE (відсортовано {c} чисел із буфера обміну)."
                ),
            )
            self.root.after(0, self._finish_success)

        except Exception as exc:
            self.root.after(0, lambda e=exc: self._finish_error(e))

    def _finish_success(self):
        self.is_busy = False
        self._set_state("IDLE (Готово до повторного запуску)")
        self._log("Сеанс успішно завершено. Lab6 залишається активним.")
        # залишаю Lab6 активним для повторної роботи
        self.root.lift()
        self.root.focus_force()

    def _finish_error(self, exc):
        self.is_busy = False
        self._set_state("ERROR")
        self._log(f"ПОМИЛКА: {exc}")
        messagebox.showerror("Помилка взаємодії", str(exc))

    def on_closing(self):
        # автоматично завершую Object2 та Object3 при виході з Lab6
        for port in (OBJECT2_PORT, OBJECT3_PORT):
            try:
                send_message(port, {"type": "SHUTDOWN"}, timeout=0.5)
            except OSError:
                pass

        #  якщо якийсь запущений підпроцес не встиг завершитися, завершую його
        time.sleep(0.15)
        for proc in self.spawned_processes:
            if proc.poll() is None:
                try:
                    proc.terminate()
                except OSError:
                    pass

        self.root.destroy()


def main():
    root = tk.Tk()
    Lab6ManagerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()