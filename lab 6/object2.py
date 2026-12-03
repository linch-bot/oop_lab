import json
import os
import random
import socket
import threading
import tkinter as tk
from tkinter import messagebox, ttk

HOST = "127.0.0.1"
PORT = 50002
COLS_COUNT = 5


def recv_json_line(conn):
    buffer = bytearray()
    while True:
        chunk = conn.recv(4096)
        if not chunk:
            break
        buffer.extend(chunk)
        if b"\n" in chunk:
            break
    if not buffer:
        return None
    line = buffer.split(b"\n", 1)[0].decode("utf-8").strip()
    return json.loads(line) if line else None


def send_json_line(conn, payload):
    data = (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8")
    conn.sendall(data)


class Object2App:
    """
    Незалежна програма Object2 (Варіант 2):
    - приймає повідомлення GENERATE (n, min, max) від Lab6;
    - генерує вектор із n дробових (double) чисел у діапазоні [Min; Max];
    - відображає їх у кількох стовпчиках і рядках;
    - записує дані у системний буфер обміну в текстовому форматі.
    """

    def __init__(self, root):
        self.root = root
        self.pid = os.getpid()
        self.running = True
        self.server_socket = None
        self.state = "IDLE"

        self.root.title(f"Object2 — Вектор чисел (PID: {self.pid})")
        self._position_window()
        self._build_ui()

        self.root.protocol("WM_DELETE_WINDOW", self.shutdown)
        self._start_server()

    def _position_window(self):
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        margin = 20
        top_y = 50
        w1 = min(380, int(sw * 0.27))
        rem_w = sw - w1 - margin * 4
        w2 = rem_w // 2
        h_win = min(500, int(sh * 0.70))
        x_pos = margin * 2 + w1
        self.root.geometry(f"{w2}x{h_win}+{x_pos}+{top_y}")

    def _build_ui(self):
        header = tk.Frame(self.root, padx=8, pady=6)
        header.pack(fill=tk.X)

        self.info_label = tk.Label(
            header,
            text="Очікування параметрів від програми Lab6...",
            font=("Segoe UI", 10, "bold"),
            anchor="w",
        )
        self.info_label.pack(fill=tk.X)

        self.state_label = tk.Label(
            header,
            text=f"Стан: {self.state} | Порт: {PORT} | PID: {self.pid}",
            font=("Segoe UI", 9),
            fg="#444444",
            anchor="w",
        )
        self.state_label.pack(fill=tk.X, pady=(2, 0))

        # таблиця для виведення вектора у кількох стовпчиках та рядках
        table_frame = tk.Frame(self.root)
        table_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 8))

        columns = ("row_num",) + tuple(f"col{i}" for i in range(1, COLS_COUNT + 1))
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings")

        self.tree.heading("row_num", text="Рядок")
        self.tree.column("row_num", width=60, anchor=tk.CENTER, stretch=False)

        for i in range(1, COLS_COUNT + 1):
            col_id = f"col{i}"
            self.tree.heading(col_id, text=f"Стовп. {i}")
            self.tree.column(col_id, width=82, anchor=tk.CENTER)

        y_scroll = ttk.Scrollbar(table_frame, orient=tk.VERTICAL, command=self.tree.yview)
        x_scroll = ttk.Scrollbar(table_frame, orient=tk.HORIZONTAL, command=self.tree.xview)
        self.tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        self.tree.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

    def _set_state(self, new_state):
        self.state = new_state
        self.state_label.config(text=f"Стан: {self.state} | Порт: {PORT} | PID: {self.pid}")

    def _start_server(self):
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            self.server_socket.bind((HOST, PORT))
            self.server_socket.listen(5)
            self.server_socket.settimeout(0.5)
        except OSError:
            messagebox.showwarning(
                "Object2 вже запущено",
                f"Порт {PORT} зайнятий — екземпляр Object2 вже працює.",
            )
            self.running = False
            self.root.destroy()
            return

        thread = threading.Thread(target=self._server_loop, daemon=True)
        thread.start()

    def _server_loop(self):
        while self.running:
            try:
                conn, _ = self.server_socket.accept()
            except socket.timeout:
                continue
            except OSError:
                break

            try:
                conn.settimeout(5.0)
                msg = recv_json_line(conn)
                if not msg:
                    continue

                msg_type = msg.get("type")

                if msg_type == "PING":
                    send_json_line(conn, {"status": "ok", "type": "PONG", "pid": self.pid})

                elif msg_type == "GENERATE":
                    done_event = threading.Event()
                    result_box = {}
                    self.root.after(
                        0,
                        lambda m=msg, rb=result_box, ev=done_event: self._handle_generate(m, rb, ev),
                    )
                    done_event.wait(timeout=15.0)
                    response = result_box.get(
                        "response", {"status": "error", "message": "Таймаут обробки Object2"}
                    )
                    send_json_line(conn, response)

                elif msg_type == "SHUTDOWN":
                    send_json_line(conn, {"status": "ok", "type": "SHUTDOWN_ACK", "pid": self.pid})
                    self.root.after(50, self.shutdown)

            except Exception as exc:
                try:
                    send_json_line(conn, {"status": "error", "message": str(exc)})
                except OSError:
                    pass
            finally:
                conn.close()

    def _handle_generate(self, msg, result_box, done_event):
        try:
            self._set_state("GENERATING")
            n = int(msg["n"])
            min_val = float(msg["min"])
            max_val = float(msg["max"])

            # 1. створення вектора n дробових чисел у діапазоні [Min; Max]
            values = [round(random.uniform(min_val, max_val), 2) for _ in range(n)]

            # 2. відображення у кількох стовпчиках та рядках
            self._set_state("DISPLAYING")
            for item in self.tree.get_children():
                self.tree.delete(item)

            for row_idx, start in enumerate(range(0, len(values), COLS_COUNT), start=1):
                chunk = values[start : start + COLS_COUNT]
                formatted = [f"{v:.2f}" for v in chunk]
                while len(formatted) < COLS_COUNT:
                    formatted.append("")
                self.tree.insert("", tk.END, values=(row_idx, *formatted))

            self.info_label.config(
                text=f"Згенеровано вектор: n = {n}, діапазон [{min_val}; {max_val}]"
            )

            # 3. запис даних у буфер обмін
            self._set_state("WRITING_CLIPBOARD")
            lines = []
            for start in range(0, len(values), COLS_COUNT):
                chunk = values[start : start + COLS_COUNT]
                lines.append("\t".join(f"{v:.2f}" for v in chunk))
            clipboard_text = "\n".join(lines)

            self.root.clipboard_clear()
            self.root.clipboard_append(clipboard_text)
            self.root.update()

            self.root.deiconify()
            self.root.lift()
            self._set_state("READY (Дані у буфері обміну)")

            result_box["response"] = {
                "status": "ok",
                "type": "OBJECT2_DONE",
                "count": len(values),
                "pid": self.pid,
            }
        except Exception as exc:
            self._set_state("ERROR")
            result_box["response"] = {"status": "error", "message": str(exc)}
        finally:
            done_event.set()

    def shutdown(self):
        if not self.running:
            return
        self.running = False
        if self.server_socket:
            try:
                self.server_socket.close()
            except OSError:
                pass
        if self.root.winfo_exists():
            self.root.destroy()


def main():
    root = tk.Tk()
    Object2App(root)
    root.mainloop()


if __name__ == "__main__":
    main()