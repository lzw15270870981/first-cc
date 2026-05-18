import tkinter as tk
from tkinter import messagebox
import math

class PomodoroTimer:
    def __init__(self):
        self.window = tk.Tk()
        self.window.title("番茄钟")
        self.window.geometry("400x500")
        self.window.resizable(False, False)
        self.window.configure(bg="#1a1a2e")

        self.work_min = 25
        self.short_break_min = 5
        self.long_break_min = 15
        self.reps = 0
        self.timer_id = None
        self.running = False

        self._build_ui()

    def _build_ui(self):
        # 标题
        self.title_label = tk.Label(
            self.window, text="准备开始", font=("Microsoft YaHei", 20, "bold"),
            fg="#e94560", bg="#1a1a2e"
        )
        self.title_label.pack(pady=(30, 10))

        # 计时器画布
        self.canvas = tk.Canvas(
            self.window, width=250, height=250, bg="#1a1a2e", highlightthickness=0
        )
        self.canvas.pack(pady=10)

        self.canvas.create_oval(25, 25, 225, 225, outline="#16213e", width=8)
        self.arc = self.canvas.create_arc(
            25, 25, 225, 225, start=90, extent=360,
            outline="#e94560", width=8, style="arc"
        )
        self.time_text = self.canvas.create_text(
            125, 125, text="25:00", fill="white",
            font=("Consolas", 36, "bold")
        )

        # 番茄计数
        self.check_label = tk.Label(
            self.window, text="", font=("Microsoft YaHei", 14),
            fg="#0f3460", bg="#1a1a2e"
        )
        self.check_label.pack(pady=5)

        # 按钮区域
        btn_frame = tk.Frame(self.window, bg="#1a1a2e")
        btn_frame.pack(pady=20)

        btn_style = {
            "font": ("Microsoft YaHei", 12),
            "width": 8,
            "relief": "flat",
            "cursor": "hand2",
        }

        self.start_btn = tk.Button(
            btn_frame, text="开始", bg="#e94560", fg="white",
            activebackground="#c23152", activeforeground="white",
            command=self._start, **btn_style
        )
        self.start_btn.grid(row=0, column=0, padx=10)

        self.reset_btn = tk.Button(
            btn_frame, text="重置", bg="#16213e", fg="white",
            activebackground="#0f3460", activeforeground="white",
            command=self._reset, **btn_style
        )
        self.reset_btn.grid(row=0, column=1, padx=10)

        # 设置区域
        settings_frame = tk.Frame(self.window, bg="#1a1a2e")
        settings_frame.pack(pady=10)

        tk.Label(
            settings_frame, text="工作", font=("Microsoft YaHei", 9),
            fg="#aaa", bg="#1a1a2e"
        ).grid(row=0, column=0, padx=5)

        self.work_spin = tk.Spinbox(
            settings_frame, from_=1, to=60, width=3,
            font=("Consolas", 10), justify="center"
        )
        self.work_spin.delete(0, "end")
        self.work_spin.insert(0, "25")
        self.work_spin.grid(row=0, column=1, padx=2)

        tk.Label(
            settings_frame, text="短休", font=("Microsoft YaHei", 9),
            fg="#aaa", bg="#1a1a2e"
        ).grid(row=0, column=2, padx=5)

        self.short_spin = tk.Spinbox(
            settings_frame, from_=1, to=30, width=3,
            font=("Consolas", 10), justify="center"
        )
        self.short_spin.delete(0, "end")
        self.short_spin.insert(0, "5")
        self.short_spin.grid(row=0, column=3, padx=2)

        tk.Label(
            settings_frame, text="长休", font=("Microsoft YaHei", 9),
            fg="#aaa", bg="#1a1a2e"
        ).grid(row=0, column=4, padx=5)

        self.long_spin = tk.Spinbox(
            settings_frame, from_=1, to=60, width=3,
            font=("Consolas", 10), justify="center"
        )
        self.long_spin.delete(0, "end")
        self.long_spin.insert(0, "15")
        self.long_spin.grid(row=0, column=5, padx=2)

        tk.Label(
            settings_frame, text="分钟", font=("Microsoft YaHei", 9),
            fg="#aaa", bg="#1a1a2e"
        ).grid(row=0, column=6, padx=5)

    def _start(self):
        if self.running:
            return
        self.work_min = int(self.work_spin.get())
        self.short_break_min = int(self.short_spin.get())
        self.long_break_min = int(self.long_spin.get())
        self.running = True
        self.reps += 1
        self._begin_phase()

    def _begin_phase(self):
        if self.reps % 8 == 0:
            seconds = self.long_break_min * 60
            self.title_label.config(text="长休息", fg="#4ecca3")
            self._notify("长休息开始", f"休息 {self.long_break_min} 分钟")
        elif self.reps % 2 == 0:
            seconds = self.short_break_min * 60
            self.title_label.config(text="短休息", fg="#4ecca3")
            self._notify("短休息开始", f"休息 {self.short_break_min} 分钟")
        else:
            seconds = self.work_min * 60
            self.title_label.config(text="专注工作", fg="#e94560")
            if self.reps > 1:
                self._notify("工作时间", f"专注 {self.work_min} 分钟")

        self.total_seconds = seconds
        self._countdown(seconds)

    def _countdown(self, count):
        minutes = count // 60
        seconds = count % 60
        self.canvas.itemconfig(self.time_text, text=f"{minutes:02d}:{seconds:02d}")

        progress = count / self.total_seconds if self.total_seconds > 0 else 0
        self.canvas.itemconfig(self.arc, extent=360 * progress)

        if count > 0:
            self.timer_id = self.window.after(1000, self._countdown, count - 1)
        else:
            self.running = False
            self.reps += 1
            tomatoes = math.floor(self.reps / 2)
            self.check_label.config(text="🍅 " * tomatoes)
            self._start()

    def _reset(self):
        if self.timer_id:
            self.window.after_cancel(self.timer_id)
        self.timer_id = None
        self.running = False
        self.reps = 0
        self.title_label.config(text="准备开始", fg="#e94560")
        self.canvas.itemconfig(self.time_text, text="25:00")
        self.canvas.itemconfig(self.arc, extent=360)
        self.check_label.config(text="")

    def _notify(self, title, message):
        self.window.bell()
        self.window.attributes("-topmost", True)
        self.window.after(100, lambda: self.window.attributes("-topmost", False))

    def run(self):
        self.window.mainloop()


if __name__ == "__main__":
    app = PomodoroTimer()
    app.run()
