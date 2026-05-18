"""B站视频作者评论区实时监控工具"""
import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext
import threading
import time
import requests
import winsound
from datetime import datetime


class BiliSession:
    """共享的请求会话，自动管理cookie"""
    _instance = None

    @classmethod
    def get(cls):
        if cls._instance is None:
            cls._instance = requests.Session()
            cls._instance.headers.update({
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Referer": "https://www.bilibili.com"
            })
            cls._instance.get("https://www.bilibili.com", timeout=10)
        return cls._instance


class VideoMonitor:
    def __init__(self, bvid, app):
        self.bvid = bvid
        self.app = app
        self.aid = None
        self.author_mid = None
        self.author_name = ""
        self.known_ids = set()
        self.first_load = True
        self.active = False

    def fetch_video_info(self):
        s = BiliSession.get()
        r = s.get(f"https://api.bilibili.com/x/web-interface/view?bvid={self.bvid}", timeout=10)
        data = r.json()
        if data["code"] != 0:
            raise Exception(data.get("message", "视频不存在"))
        self.aid = data["data"]["aid"]
        self.author_mid = str(data["data"]["owner"]["mid"])
        self.author_name = data["data"]["owner"]["name"]

    def fetch_comments(self):
        s = BiliSession.get()
        author_comments = []
        seen_rpids = set()

        def collect(reply):
            if str(reply["member"]["mid"]) == self.author_mid and reply["rpid"] not in seen_rpids:
                seen_rpids.add(reply["rpid"])
                author_comments.append(reply)

        # 遍历主评论（按热度，最多5页=100条主评论）
        next_offset = 0
        for _ in range(5):
            url = f"https://api.bilibili.com/x/v2/reply/main?type=1&oid={self.aid}&mode=3&next={next_offset}"
            r = s.get(url, timeout=10)
            data = r.json()
            if data["code"] != 0 or not data.get("data"):
                break
            # UP主置顶评论
            top = data["data"].get("top", {}).get("upper")
            if top:
                collect(top)
            replies = data["data"].get("replies") or []
            if not replies:
                break
            for reply in replies:
                # 主评论是否是作者
                collect(reply)
                # 展开子评论（API预览只返回3条，需要单独请求完整列表）
                rcount = reply.get("rcount", 0)
                if rcount > 0:
                    self._fetch_sub_replies(s, reply["rpid"], seen_rpids, author_comments)
            cursor = data["data"].get("cursor", {})
            if cursor.get("is_end"):
                break
            next_offset = cursor.get("next", 0)

        author_comments.sort(key=lambda c: c["ctime"])
        return author_comments

    def _fetch_sub_replies(self, session, root_rpid, seen_rpids, author_comments):
        """获取某条主评论下的所有子评论，筛选作者的"""
        for pn in range(1, 6):
            url = f"https://api.bilibili.com/x/v2/reply/reply?type=1&oid={self.aid}&root={root_rpid}&pn={pn}&ps=20"
            r = session.get(url, timeout=10)
            data = r.json()
            if data["code"] != 0 or not data.get("data"):
                break
            replies = data["data"].get("replies") or []
            if not replies:
                break
            for sub in replies:
                if str(sub["member"]["mid"]) == self.author_mid and sub["rpid"] not in seen_rpids:
                    seen_rpids.add(sub["rpid"])
                    author_comments.append(sub)
            page_info = data["data"].get("page", {})
            total = page_info.get("count", 0)
            if pn * 20 >= total:
                break

    def poll(self):
        try:
            comments = self.fetch_comments()
            new_comments = []
            for c in comments:
                if c["rpid"] not in self.known_ids:
                    self.known_ids.add(c["rpid"])
                    if not self.first_load:
                        new_comments.append(c)
                    else:
                        self.app.root.after(0, self.app.add_message, self, c, False)
            self.first_load = False
            for c in new_comments:
                self.app.root.after(0, self.app.add_message, self, c, True)
        except Exception as e:
            self.app.root.after(0, self.app.set_status, f"[{self.bvid}] 获取失败: {e}")


class App:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("B站作者评论监控")
        self.root.geometry("700x600")
        self.root.configure(bg="#f0f0f0")
        self.monitors = {}
        self.polling = False
        self.poll_thread = None
        self.build_ui()

    def build_ui(self):
        top = tk.Frame(self.root, bg="#fff", padx=12, pady=10)
        top.pack(fill=tk.X)

        tk.Label(top, text="BV号:", bg="#fff", font=("", 10)).pack(side=tk.LEFT)
        self.bv_entry = tk.Entry(top, width=20, font=("", 10))
        self.bv_entry.pack(side=tk.LEFT, padx=(6, 10))
        self.bv_entry.bind("<Return>", lambda e: self.add_video())

        self.add_btn = tk.Button(top, text="添加监控", command=self.add_video,
                                 bg="#00a1d6", fg="#fff", relief=tk.FLAT, padx=12, pady=4)
        self.add_btn.pack(side=tk.LEFT)

        self.toggle_btn = tk.Button(top, text="开始全部", command=self.toggle_polling,
                                    bg="#4caf50", fg="#fff", relief=tk.FLAT, padx=12, pady=4)
        self.toggle_btn.pack(side=tk.LEFT, padx=(10, 0))

        # 监控列表
        list_frame = tk.Frame(self.root, bg="#e8e8e8", padx=12, pady=6)
        list_frame.pack(fill=tk.X)
        tk.Label(list_frame, text="监控列表:", bg="#e8e8e8", font=("", 9)).pack(side=tk.LEFT)
        self.list_label = tk.Label(list_frame, text="无", bg="#e8e8e8", font=("", 9), fg="#666")
        self.list_label.pack(side=tk.LEFT, padx=6)

        # 聊天区域
        self.chat = scrolledtext.ScrolledText(self.root, wrap=tk.WORD, font=("Microsoft YaHei", 10),
                                              state=tk.DISABLED, bg="#fafafa", relief=tk.FLAT, padx=10, pady=10)
        self.chat.pack(fill=tk.BOTH, expand=True, padx=8, pady=(8, 0))
        self.chat.tag_configure("author", foreground="#00a1d6", font=("Microsoft YaHei", 10, "bold"))
        self.chat.tag_configure("time", foreground="#999", font=("Microsoft YaHei", 8))
        self.chat.tag_configure("content", foreground="#333", font=("Microsoft YaHei", 10))
        self.chat.tag_configure("new", background="#e6f7ff")
        self.chat.tag_configure("separator", foreground="#ddd")

        # 状态栏
        status_frame = tk.Frame(self.root, bg="#fff", padx=12, pady=6)
        status_frame.pack(fill=tk.X)
        self.status_label = tk.Label(status_frame, text="就绪", bg="#fff", font=("", 9), fg="#999", anchor=tk.W)
        self.status_label.pack(fill=tk.X)

    def add_video(self):
        bvid = self.bv_entry.get().strip()
        if not bvid:
            return
        if not bvid.startswith("BV"):
            bvid = "BV" + bvid
        if bvid in self.monitors:
            messagebox.showinfo("提示", f"{bvid} 已在监控列表中")
            return

        self.set_status(f"正在获取 {bvid} 视频信息...")
        monitor = VideoMonitor(bvid, self)

        def do_fetch():
            try:
                monitor.fetch_video_info()
                self.monitors[bvid] = monitor
                self.root.after(0, self._on_video_added, monitor)
            except Exception as e:
                self.root.after(0, lambda: messagebox.showerror("错误", f"获取视频信息失败: {e}"))
                self.root.after(0, lambda: self.set_status("就绪"))

        threading.Thread(target=do_fetch, daemon=True).start()
        self.bv_entry.delete(0, tk.END)

    def _on_video_added(self, monitor):
        names = [f"{m.author_name}({m.bvid})" for m in self.monitors.values()]
        self.list_label.config(text=" | ".join(names))
        self.set_status(f"已添加: {monitor.author_name} ({monitor.bvid})")
        self.add_chat_line(f"--- 已添加监控: {monitor.author_name} ({monitor.bvid}) ---", "separator")

    def toggle_polling(self):
        if not self.monitors:
            messagebox.showinfo("提示", "请先添加至少一个视频")
            return
        if self.polling:
            self.polling = False
            self.toggle_btn.config(text="开始全部", bg="#4caf50")
            self.set_status("已停止监控")
        else:
            self.polling = True
            self.toggle_btn.config(text="停止全部", bg="#ff6b6b")
            self.set_status("监控中...")
            self.poll_thread = threading.Thread(target=self._poll_loop, daemon=True)
            self.poll_thread.start()

    def _poll_loop(self):
        while self.polling:
            for monitor in list(self.monitors.values()):
                if not self.polling:
                    break
                monitor.poll()
            if self.polling:
                now = datetime.now().strftime("%H:%M:%S")
                self.root.after(0, self.set_status, f"监控中 | 上次更新: {now} | 30秒后刷新")
                time.sleep(30)

    def add_message(self, monitor, comment, is_new):
        ctime = datetime.fromtimestamp(comment["ctime"]).strftime("%Y-%m-%d %H:%M:%S")
        content = comment["content"]["message"]

        self.chat.config(state=tk.NORMAL)
        tag = "new" if is_new else None

        self.chat.insert(tk.END, f"{monitor.author_name}", "author")
        self.chat.insert(tk.END, f"  {monitor.bvid}\n", "time")
        if tag:
            self.chat.insert(tk.END, f"{content}\n", (tag, "content"))
        else:
            self.chat.insert(tk.END, f"{content}\n", "content")
        self.chat.insert(tk.END, f"{ctime}\n\n", "time")
        self.chat.config(state=tk.DISABLED)
        self.chat.see(tk.END)

        if is_new:
            winsound.MessageBeep(winsound.MB_ICONASTERISK)
            self.show_notification(monitor.author_name, content)

    def add_chat_line(self, text, tag):
        self.chat.config(state=tk.NORMAL)
        self.chat.insert(tk.END, f"{text}\n\n", tag)
        self.chat.config(state=tk.DISABLED)
        self.chat.see(tk.END)

    def show_notification(self, author, content):
        notif = tk.Toplevel(self.root)
        notif.title("新评论")
        notif.geometry("300x80+{}+{}".format(
            self.root.winfo_screenwidth() - 320,
            self.root.winfo_screenheight() - 130
        ))
        notif.attributes("-topmost", True)
        notif.configure(bg="#fff")
        tk.Label(notif, text=f"{author} 发表了新评论:", bg="#fff", fg="#00a1d6",
                 font=("Microsoft YaHei", 9, "bold"), anchor=tk.W).pack(fill=tk.X, padx=10, pady=(8, 2))
        msg = content[:50] + "..." if len(content) > 50 else content
        tk.Label(notif, text=msg, bg="#fff", fg="#333",
                 font=("Microsoft YaHei", 9), anchor=tk.W, wraplength=280).pack(fill=tk.X, padx=10)
        notif.after(5000, notif.destroy)

    def set_status(self, text):
        self.status_label.config(text=text)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    App().run()
