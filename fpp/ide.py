import os
import re
import sys
import builtins
import tkinter as tk
from tkinter import filedialog, messagebox


try:
    import fpp_ext
    from fpp import run_source, FppError

except Exception as e:
    root = tk.Tk()
    root.withdraw()
    messagebox.showerror("F++ IDE", f"Не удалось загрузить F++ runtime:\n{e}")
    sys.exit(1)


BG = "#0b0e14"
PANEL = "#11151c"
EDITOR_BG = "#0d1117"
FG = "#e6edf3"
MUTED = "#8b949e"
ACCENT = "#4da3ff"
BORDER = "#232834"
ACTIVE = "#1a202b"
GREEN = "#7ee787"
PURPLE = "#d2a8ff"
YELLOW = "#e3b341"
RED = "#ff7b72"


FPP_KEYWORDS = [
    "let",
    "if",
    "else",
    "while",
    "for",
    "in",
    "func",
    "return",
    "break",
    "continue",
    "true",
    "false",
    "null",
    "and",
    "or",
    "not",
    "print",
]

FPP_BUILTINS = [
    "len",
    "push",
    "append",
    "pop",
    "range",
    "str",
    "num",
    "typeof",
    "input",
    "upper",
    "lower",
    "trim",
    "split",
    "join",
    "contains",
    "abs",
    "floor",
    "ceil",
    "min",
    "max",
    "keys",
    "values",
    "has",
    "remove",
    "use",
    "import",

    # file
    "file_read",
    "file_write",
    "file_append",
    "file_exists",
    "file_delete",
    "file_list",
    "file_join",
    "file_ext",

    # math
    "math_pi",
    "math_e",
    "math_sqrt",
    "math_pow",
    "math_sin",
    "math_cos",
    "math_tan",
    "math_log",
    "math_exp",
    "math_round",

    # random
    "random_int",
    "random_float",
    "random_choice",
    "random_shuffle",
    "random_seed",

    # time
    "time_now",
    "time_ms",
    "time_sleep",
    "time_date",

    # json
    "json_encode",
    "json_decode",
]

WINDOW_FUNCTIONS = [
    "window_create",
    "window_label",
    "window_button",
    "window_entry",
    "window_set_text",
    "window_get_text",
    "window_close",
    "window_quit",
    "window_message",
    "window_run",
    "window_after",
    "window_cancel",
    "window_on_close",

    # images
    "window_image",
    "window_button_image",
    "window_image_set",
    "window_icon",

    # menus
    "window_menu_create",
    "window_menu_add",
    "window_menu_add_image",
    "window_menu_separator",
    "window_set_menu",

    # dialogs
    "window_open_file",
    "window_save_file",
]

FPP_BUILTINS += [
    # lang
    "throw",
    "assert",

    # string
    "string_find",
    "string_replace",
    "string_starts",
    "string_ends",
    "string_substr",
    "string_char_at",
    "string_repeat",
    "string_reverse",
    "string_format",

    # net
    "http_get",
    "http_post",
    "http_post_json",
    "http_post_form",
    "http_download",
    "http_set_verify",
    "url_encode",
    "url_decode",
    "url_parse",
    "tcp_connect",
    "tcp_listen",
    "tcp_accept",
    "tcp_send",
    "tcp_recv",
    "tcp_set_timeout",
    "tcp_close",
    "net_local_ip",
    "net_hostname",
    "net_lookup",

    # os
    "os_name",
    "os_arch",
    "os_user",
    "os_home",
    "os_temp",
    "os_cwd",
    "os_chdir",
    "os_mkdir",
    "os_mkdirs",
    "os_remove_dir",
    "os_env_get",
    "os_env_set",
    "os_env_del",
    "os_env_all",
    "os_run",
    "os_exec",
    "os_open",
    "os_clipboard_get",
    "os_clipboard_set",
    "os_sleep",
    "os_beep",
    "os_args",
    "os_path_abs",
    "os_path_dir",
    "os_path_base",
    "os_path_exists",
]

class TextWriter:
    def __init__(self, write_func):
        self.write_func = write_func

    def write(self, s):
        self.write_func(s)

    def flush(self):
        pass


def install_console_input(app):
    def console_input(prompt=""):
        return app.console_input(prompt)

    builtins.input = console_input


class FppIDE:
    TAG_NAMES = [
        "comment",
        "string",
        "number",
        "keyword",
        "builtin",
    ]

    AUTOCOMPLETE_NAV_KEYS = {
        "Up",
        "Down",
        "Tab",
        "Return",
        "KP_Enter",
        "Escape",
    }

    def __init__(self, root):
        self.root = root
        self.current_file = None
        self._highlight_job = None
        self._autocomplete_job = None
        self.running = False
        self._input_var = None
        self.completion_items = []

        builtins.FPP_UI_MASTER = root
        install_console_input(self)

        self.setup_window()
        self.setup_menu()
        self.setup_toolbar()
        self.setup_layout()
        self.setup_editor()
        self.setup_output()
        self.setup_status()
        self.setup_completion()
        self.setup_patterns()
        self.setup_tags()
        self.build_completion_database()

        self.load_sample()
        self.refresh_editor()
        self.set_title()

    # ---------------- UI ----------------

    def setup_window(self):
        self.root.title("F++ IDE v0.5")
        self.root.geometry("1250x780")
        self.root.minsize(980, 640)
        self.root.configure(bg=BG)

        self.root.grid_columnconfigure(0, weight=1)
        self.root.grid_rowconfigure(1, weight=1)

    def setup_menu(self):
        menubar = tk.Menu(
            self.root,
            bg=PANEL,
            fg=FG,
            activebackground=ACTIVE,
            activeforeground=FG,
            relief="flat",
            borderwidth=0,
        )

        filemenu = tk.Menu(
            menubar,
            tearoff=0,
            bg=PANEL,
            fg=FG,
            activebackground=ACTIVE,
            activeforeground=FG,
            relief="flat",
            borderwidth=0,
        )

        filemenu.add_command(label="New", command=self.new_file, accelerator="Ctrl+N")
        filemenu.add_command(label="Open...", command=self.open_file, accelerator="Ctrl+O")
        filemenu.add_command(label="Save", command=self.save_file, accelerator="Ctrl+S")
        filemenu.add_command(label="Save As...", command=self.save_file_as)
        filemenu.add_separator()
        filemenu.add_command(label="Exit", command=self.root.quit)

        runmenu = tk.Menu(
            menubar,
            tearoff=0,
            bg=PANEL,
            fg=FG,
            activebackground=ACTIVE,
            activeforeground=FG,
            relief="flat",
            borderwidth=0,
        )

        runmenu.add_command(label="Run", command=self.run_code, accelerator="Ctrl+R")

        helpmenu = tk.Menu(
            menubar,
            tearoff=0,
            bg=PANEL,
            fg=FG,
            activebackground=ACTIVE,
            activeforeground=FG,
            relief="flat",
            borderwidth=0,
        )

        helpmenu.add_command(label="About", command=self.show_about)

        menubar.add_cascade(label="File", menu=filemenu)
        menubar.add_cascade(label="Run", menu=runmenu)
        menubar.add_cascade(label="Help", menu=helpmenu)

        self.root.config(menu=menubar)

        self.root.bind_all("<Control-n>", lambda e: self.new_file())
        self.root.bind_all("<Control-o>", lambda e: self.open_file())
        self.root.bind_all("<Control-s>", lambda e: self.save_file())
        self.root.bind_all("<Control-r>", lambda e: self.run_code())

    def make_tool_button(self, parent, text, command, accent=False):
        if accent:
            bg = ACCENT
            fg = "#05080d"
            active_bg = "#6ab7ff"
            active_fg = "#05080d"
            font = ("Consolas", 10, "bold")
        else:
            bg = PANEL
            fg = FG
            active_bg = ACTIVE
            active_fg = FG
            font = ("Consolas", 10)

        return tk.Button(
            parent,
            text=text,
            command=command,
            bg=bg,
            fg=fg,
            activebackground=active_bg,
            activeforeground=active_fg,
            relief="flat",
            bd=0,
            padx=14,
            pady=6,
            cursor="hand2",
            font=font,
        )

    def setup_toolbar(self):
        toolbar = tk.Frame(
            self.root,
            bg=PANEL,
            highlightthickness=1,
            highlightbackground=BORDER,
        )

        toolbar.grid(row=0, column=0, sticky="ew")

        self.run_button = self.make_tool_button(toolbar, "RUN", self.run_code, accent=True)
        self.run_button.pack(side=tk.LEFT, padx=(8, 4), pady=6)

        self.make_tool_button(toolbar, "OPEN", self.open_file).pack(side=tk.LEFT, padx=4, pady=6)
        self.make_tool_button(toolbar, "SAVE", self.save_file).pack(side=tk.LEFT, padx=4, pady=6)
        self.make_tool_button(toolbar, "CLEAR OUTPUT", self.clear_output).pack(side=tk.LEFT, padx=4, pady=6)

        title = tk.Label(
            toolbar,
            text="F++ IDE // modern",
            bg=PANEL,
            fg=MUTED,
            font=("Consolas", 10, "bold"),
        )

        title.pack(side=tk.RIGHT, padx=10)

    def setup_layout(self):
        self.main = tk.Frame(self.root, bg=BG)
        self.main.grid(row=1, column=0, sticky="nsew")

        self.main.grid_rowconfigure(0, weight=3)
        self.main.grid_rowconfigure(1, weight=1)
        self.main.grid_columnconfigure(0, weight=1)

        self.editor_frame = tk.Frame(self.main, bg=BG)
        self.editor_frame.grid(row=0, column=0, sticky="nsew", padx=8, pady=(0, 6))

        self.output_frame = tk.Frame(self.main, bg=BG)
        self.output_frame.grid(row=1, column=0, sticky="nsew")

    def setup_editor(self):
        self.editor_frame.grid_rowconfigure(0, weight=1)
        self.editor_frame.grid_columnconfigure(1, weight=1)

        self.line_numbers = tk.Text(
            self.editor_frame,
            width=4,
            font=("Consolas", 11),
            bg="#0f1319",
            fg="#5c6370",
            relief="flat",
            state=tk.DISABLED,
            takefocus=0,
            padx=6,
            pady=10,
            highlightthickness=0,
        )

        self.editor = tk.Text(
            self.editor_frame,
            wrap="none",
            font=("Consolas", 11),
            bg=EDITOR_BG,
            fg=FG,
            insertbackground=FG,
            selectbackground="#264f78",
            selectforeground=FG,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT,
            undo=True,
            padx=10,
            pady=10,
        )

        self.editor_y_scrollbar = tk.Scrollbar(
            self.editor_frame,
            orient=tk.VERTICAL,
            command=self.editor.yview,
            bg="#11151c",
            troughcolor=BG,
            activebackground="#2a3140",
            relief="flat",
            width=12,
        )

        self.editor_x_scrollbar = tk.Scrollbar(
            self.editor_frame,
            orient=tk.HORIZONTAL,
            command=self.editor.xview,
            bg="#11151c",
            troughcolor=BG,
            activebackground="#2a3140",
            relief="flat",
            width=12,
        )

        self.editor.configure(yscrollcommand=self.on_editor_yscroll, xscrollcommand=self.editor_x_scrollbar.set)

        self.line_numbers.grid(row=0, column=0, sticky="ns")
        self.editor.grid(row=0, column=1, sticky="nsew")
        self.editor_y_scrollbar.grid(row=0, column=2, sticky="ns")
        self.editor_x_scrollbar.grid(row=1, column=1, sticky="ew")

        self.editor.bind("<Key>", self.on_editor_key_press)
        self.editor.bind("<KeyRelease>", self.on_editor_key_release)
        self.editor.bind("<Button-1>", lambda e: self.hide_completion())
        self.editor.bind("<ButtonRelease-1>", self.update_cursor_status)
        self.editor.bind("<MouseWheel>", self.on_editor_mousewheel)

    def setup_output(self):
        self.output_frame.grid_rowconfigure(0, weight=1)
        self.output_frame.grid_columnconfigure(0, weight=1)

        self.output = tk.Text(
            self.output_frame,
            wrap="none",
            height=8,
            font=("Consolas", 10),
            bg=PANEL,
            fg="#d1d5db",
            insertbackground=FG,
            relief="flat",
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT,
            state=tk.DISABLED,
            padx=10,
            pady=10,
        )

        self.output_y_scrollbar = tk.Scrollbar(
            self.output_frame,
            orient=tk.VERTICAL,
            command=self.output.yview,
            bg="#11151c",
            troughcolor=BG,
            activebackground="#2a3140",
            relief="flat",
            width=12,
        )

        self.output_x_scrollbar = tk.Scrollbar(
            self.output_frame,
            orient=tk.HORIZONTAL,
            command=self.output.xview,
            bg="#11151c",
            troughcolor=BG,
            activebackground="#2a3140",
            relief="flat",
            width=12,
        )

        self.output.configure(
            yscrollcommand=self.output_y_scrollbar.set,
            xscrollcommand=self.output_x_scrollbar.set,
        )

        self.output.grid(row=0, column=0, sticky="nsew")
        self.output_y_scrollbar.grid(row=0, column=1, sticky="ns")
        self.output_x_scrollbar.grid(row=1, column=0, sticky="ew")

        self.input_bar = tk.Frame(self.output_frame, bg=BG)
        self.input_bar.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(6, 0))

        self.input_prompt_label = tk.Label(
            self.input_bar,
            text=">",
            bg=BG,
            fg=ACCENT,
            font=("Consolas", 11, "bold"),
            padx=6,
        )

        self.input_prompt_label.pack(side=tk.LEFT)

        self.input_entry = tk.Entry(
            self.input_bar,
            bg=PANEL,
            fg=FG,
            insertbackground=FG,
            relief="solid",
            bd=1,
            highlightthickness=1,
            highlightbackground=BORDER,
            highlightcolor=ACCENT,
            font=("Consolas", 10),
            state=tk.DISABLED,
        )

        self.input_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.input_entry.bind("<Return>", self.submit_input)

        self.send_button = self.make_tool_button(self.input_bar, "SEND", self.submit_input)
        self.send_button.pack(side=tk.RIGHT, padx=(6, 0))

    def setup_status(self):
        self.status_bar = tk.Frame(self.root, bg=PANEL)
        self.status_bar.grid(row=2, column=0, sticky="ew")

        self.status_bar.grid_columnconfigure(0, weight=1)

        self.status = tk.Label(
            self.status_bar,
            text="Ready",
            anchor="w",
            bg=PANEL,
            fg=MUTED,
            padx=8,
            pady=4,
            font=("Consolas", 9),
        )

        self.status.grid(row=0, column=0, sticky="ew")

        self.version_label = tk.Label(
            self.status_bar,
            text="F++ v0.5 | autocomplete: on",
            bg=PANEL,
            fg=MUTED,
            padx=8,
            pady=4,
            font=("Consolas", 9),
        )

        self.version_label.grid(row=0, column=1, sticky="e")

    def setup_completion(self):
        self.completion_popup = tk.Toplevel(self.root)
        self.completion_popup.withdraw()
        self.completion_popup.overrideredirect(True)
        self.completion_popup.configure(bg=BORDER)

        try:
            self.completion_popup.attributes("-topmost", True)
        except Exception:
            pass

        self.completion_list = tk.Listbox(
            self.completion_popup,
            font=("Consolas", 10),
            bg=EDITOR_BG,
            fg=FG,
            selectbackground=ACCENT,
            selectforeground="#05080d",
            relief="flat",
            highlightthickness=0,
            activestyle="none",
            height=8,
            exportselection=False,
        )

        self.completion_list.pack(fill=tk.BOTH, expand=True, padx=1, pady=1)
        self.completion_list.bind("<ButtonRelease-1>", lambda e: self.accept_completion())

    def setup_patterns(self):
        self.pattern_comment_string = re.compile(
            r'//.*?$|"(?:[^"\\\n]|\\.)*"',
            re.M
        )

        self.pattern_number = re.compile(
            r"\b\d+\.\d+\b|\b\d+\b"
        )

        self.pattern_keyword = re.compile(
            r"\b(" + "|".join(FPP_KEYWORDS) + r")\b"
        )

        all_builtins = FPP_BUILTINS + WINDOW_FUNCTIONS

        self.pattern_builtin = re.compile(
            r"\b(" + "|".join(all_builtins) + r")\b"
        )
    def setup_tags(self):
        self.editor.tag_configure("comment", foreground="#6a737d", font=("Consolas", 11, "italic"))
        self.editor.tag_configure("string", foreground="#a5d6ff")
        self.editor.tag_configure("number", foreground="#79c0ff")
        self.editor.tag_configure("keyword", foreground=RED)
        self.editor.tag_configure("builtin", foreground=PURPLE)

    def build_completion_database(self):
        self.completion_database = []

        for kw in FPP_KEYWORDS:
            if kw in ("print", "return", "let", "if", "while", "for", "func"):
                insert = kw + " "
            else:
                insert = kw

            self.completion_database.append({
                "name": kw,
                "label": kw,
                "insert": insert,
                "cursor": len(insert),
                "kind": "keyword",
            })

        for fn in FPP_BUILTINS + WINDOW_FUNCTIONS:
            if fn in ("use", "import"):
                insert = fn + '("")'
                cursor = len(fn) + 2
                label = fn + '("")'
            else:
                insert = fn + "()"
                cursor = len(fn) + 1
                label = fn + "()"

            self.completion_database.append({
                "name": fn,
                "label": label,
                "insert": insert,
                "cursor": cursor,
                "kind": "func",
            })

    def load_sample(self):
        sample = """// F++ v0.7 demo

print("demo script!")

"""
        self.editor.insert("1.0", sample)

    # ---------------- editor helpers ----------------

    def refresh_editor(self):
        self.highlight()
        self.update_line_numbers()

    def highlight(self):
        for tag in self.TAG_NAMES:
            self.editor.tag_remove(tag, "1.0", tk.END)

        text = self.editor.get("1.0", "end-1c")
        excluded = []

        for match in self.pattern_comment_string.finditer(text):
            start, end = match.span()
            token = match.group(0)
            tag = "comment" if token.startswith("//") else "string"
            self.add_tag(tag, start, end)
            excluded.append((start, end))

        def overlaps(start, end):
            for s, e in excluded:
                if start < e and end > s:
                    return True
            return False

        for pattern, tag in (
            (self.pattern_number, "number"),
            (self.pattern_keyword, "keyword"),
            (self.pattern_builtin, "builtin"),
        ):
            for match in pattern.finditer(text):
                start, end = match.span()
                if not overlaps(start, end):
                    self.add_tag(tag, start, end)

        self.editor.tag_raise("comment")
        self.editor.tag_raise("string")

    def add_tag(self, tag, start, end):
        self.editor.tag_add(
            tag,
            f"1.0+{start}c",
            f"1.0+{end}c"
        )

    def update_line_numbers(self):
        self.line_numbers.configure(state=tk.NORMAL)
        self.line_numbers.delete("1.0", tk.END)

        count = int(self.editor.index("end-1c").split(".")[0])

        if count > 0:
            self.line_numbers.insert("1.0", "\n".join(str(i) for i in range(1, count + 1)))

        self.line_numbers.configure(width=max(4, len(str(count)) + 1))
        self.line_numbers.configure(state=tk.DISABLED)

    def on_editor_yscroll(self, first, last):
        self.editor_y_scrollbar.set(first, last)

        try:
            self.line_numbers.yview_moveto(first)
        except Exception:
            pass

    def schedule_highlight(self):
        if self._highlight_job is not None:
            self.root.after_cancel(self._highlight_job)

        self._highlight_job = self.root.after(120, self.refresh_editor)

    def schedule_autocomplete(self):
        if self._autocomplete_job is not None:
            self.root.after_cancel(self._autocomplete_job)

        self._autocomplete_job = self.root.after(120, self.show_completion)

    # ---------------- key handling ----------------

    def on_editor_mousewheel(self, event):
        self.hide_completion()

    def on_editor_key_press(self, event):
        if self.is_completion_visible():
            if event.keysym == "Down":
                self.completion_select(1)
                return "break"

            if event.keysym == "Up":
                self.completion_select(-1)
                return "break"

            if event.keysym in ("Tab", "Return", "KP_Enter"):
                self.accept_completion()
                return "break"

            if event.keysym == "Escape":
                self.hide_completion()
                return "break"

        if event.keysym == "BackSpace":
            return self.handle_backspace()

        if event.state & 4:
            return

        if not event.char:
            return

        if event.char == "(":
            self.hide_completion()
            return self.insert_pair("(", ")")

        if event.char == "[":
            self.hide_completion()
            return self.insert_pair("[", "]")

        if event.char == "{":
            self.hide_completion()
            return self.insert_pair("{", "}")

        if event.char == ")":
            return self.skip_char(")")

        if event.char == "]":
            return self.skip_char("]")

        if event.char == "}":
            return self.skip_char("}")

        if event.char == '"':
            self.hide_completion()
            return self.insert_quote()

        return

    def on_editor_key_release(self, event):
        self.update_cursor_status()

        if event.keysym in self.AUTOCOMPLETE_NAV_KEYS:
            return

        self.schedule_highlight()
        self.schedule_autocomplete()

    def handle_backspace(self):
        if self.editor.tag_ranges(tk.SEL):
            return None

        try:
            prev_char = self.editor.get("insert-1c", tk.INSERT)
            next_char = self.editor.get(tk.INSERT, "insert+1c")
        except Exception:
            return None

        if prev_char + next_char in ("()", "[]", "{}", '""'):
            self.editor.delete("insert-1c", "insert+1c")
            self.schedule_highlight()
            return "break"

        return None

    def insert_pair(self, open_char, close_char):
        if self.editor.tag_ranges(tk.SEL):
            return None

        self.editor.insert(tk.INSERT, open_char + close_char)
        self.editor.mark_set(tk.INSERT, "insert-1c")
        self.schedule_highlight()
        return "break"

    def insert_quote(self):
        if self.editor.tag_ranges(tk.SEL):
            return None

        try:
            next_char = self.editor.get(tk.INSERT, "insert+1c")
        except Exception:
            next_char = ""

        if next_char == '"':
            self.editor.mark_set(tk.INSERT, "insert+1c")
            return "break"

        self.editor.insert(tk.INSERT, '""')
        self.editor.mark_set(tk.INSERT, "insert-1c")
        self.schedule_highlight()
        return "break"

    def skip_char(self, char):
        if self.editor.tag_ranges(tk.SEL):
            return None

        try:
            next_char = self.editor.get(tk.INSERT, "insert+1c")
        except Exception:
            next_char = ""

        if next_char == char:
            self.editor.mark_set(tk.INSERT, "insert+1c")
            return "break"

        return None

    # ---------------- autocomplete ----------------

    def get_current_word(self):
        try:
            index = self.editor.index(tk.INSERT)
            line = self.editor.get(f"{index} linestart", index)
        except Exception:
            return "", 0

        match = re.search(r"([A-Za-z_][A-Za-z0-9_]*)$", line)

        if not match:
            return "", 0

        return match.group(1), match.start(1)

    def collect_completions(self, prefix):
        prefix_lower = prefix.lower()
        items = []

        for item in self.completion_database:
            if item["name"].lower().startswith(prefix_lower):
                items.append(item)

        text = self.editor.get("1.0", "end-1c")
        words = set(re.findall(r"\b[a-zA-Z_][a-zA-Z0-9_]*\b", text))

        static_names = {item["name"] for item in self.completion_database}

        for word in words:
            if word in static_names:
                continue

            if word.lower().startswith(prefix_lower):
                items.append({
                    "name": word,
                    "label": word,
                    "insert": word,
                    "cursor": len(word),
                    "kind": "var",
                })

        kind_order = {
            "keyword": 0,
            "func": 1,
            "var": 2,
        }

        items.sort(key=lambda x: (
            x["name"].lower() != prefix_lower,
            kind_order.get(x.get("kind"), 3),
            x["name"].lower()
        ))

        return items

    def show_completion(self):
        prefix, start_col = self.get_current_word()

        if len(prefix) < 1:
            self.hide_completion()
            return

        items = self.collect_completions(prefix)

        if not items:
            self.hide_completion()
            return

        self.completion_items = items[:12]

        self.completion_list.delete(0, tk.END)

        max_len = 0

        for item in self.completion_items:
            self.completion_list.insert(tk.END, item["label"])
            max_len = max(max_len, len(item["label"]))

        self.completion_list.select_set(0)
        self.completion_list.activate(0)

        bbox = self.editor.bbox(tk.INSERT)

        if bbox is None:
            self.hide_completion()
            return

        x, y, cell_w, cell_h = bbox

        x = self.editor.winfo_rootx() + x + 18
        y = self.editor.winfo_rooty() + y + cell_h + 6

        width = max(240, max_len * 9 + 45)
        height = min(len(self.completion_items), 10) * 22 + 6

        self.completion_popup.geometry(f"{width}x{height}+{x}+{y}")
        self.completion_popup.deiconify()
        self.completion_popup.lift()

    def hide_completion(self):
        if self.completion_popup is not None and self.completion_popup.winfo_exists():
            self.completion_popup.withdraw()

    def is_completion_visible(self):
        return (
            self.completion_popup is not None
            and self.completion_popup.winfo_exists()
            and self.completion_popup.winfo_viewable()
        )

    def completion_select(self, delta):
        if not self.is_completion_visible():
            return

        size = self.completion_list.size()

        if size == 0:
            return

        sel = self.completion_list.curselection()
        idx = int(sel[0]) if sel else 0
        idx = (idx + delta) % size

        self.completion_list.select_clear(0, tk.END)
        self.completion_list.select_set(idx)
        self.completion_list.activate(idx)
        self.completion_list.see(idx)

    def accept_completion(self):
        if not self.is_completion_visible():
            return

        sel = self.completion_list.curselection()

        if not sel:
            self.hide_completion()
            return

        item = self.completion_items[int(sel[0])]

        prefix, start_col = self.get_current_word()
        line = self.editor.index(tk.INSERT).split(".")[0]

        start_index = f"{line}.{start_col}"
        end_index = tk.INSERT

        self.editor.delete(start_index, end_index)
        self.editor.insert(start_index, item["insert"])

        new_col = start_col + item["cursor"]
        self.editor.mark_set(tk.INSERT, f"{line}.{new_col}")

        self.hide_completion()
        self.schedule_highlight()

    # ---------------- status/files ----------------

    def update_cursor_status(self, event=None):
        try:
            line, col = self.editor.index(tk.INSERT).split(".")
            name = os.path.basename(self.current_file) if self.current_file else "untitled.fpp"
            self.status.config(text=f"{name} | Ln {line}, Col {col}")

        except Exception:
            pass

    def set_title(self):
        name = os.path.basename(self.current_file) if self.current_file else "untitled.fpp"
        self.root.title(f"F++ IDE - {name}")
        self.update_cursor_status()

    def write_output(self, s):
        self.output.configure(state=tk.NORMAL)
        self.output.insert(tk.END, s)
        self.output.see(tk.END)
        self.output.configure(state=tk.DISABLED)

    def clear_output(self):
        self.output.configure(state=tk.NORMAL)
        self.output.delete("1.0", tk.END)
        self.output.configure(state=tk.DISABLED)

    def console_input(self, prompt=""):
        if not self.running:
            return ""

        self.hide_completion()
        self.write_output(prompt)

        self.input_entry.configure(state=tk.NORMAL)
        self.input_entry.delete(0, tk.END)
        self.input_entry.focus_set()

        self._input_var = tk.StringVar()
        self.root.wait_variable(self._input_var)

        value = self._input_var.get()
        self._input_var = None

        self.input_entry.configure(state=tk.DISABLED)
        self.write_output(value + "\n")

        return value

    def submit_input(self, event=None):
        if self._input_var is None:
            return "break"

        self._input_var.set(self.input_entry.get())
        return "break"

    def new_file(self):
        text = self.editor.get("1.0", "end-1c").strip()

        if text:
            answer = messagebox.askyesno(
                "New File",
                "Создать новый файл?\n\nТекущий несохранённый текст будет потерян."
            )

            if not answer:
                return

        self.hide_completion()
        self.editor.delete("1.0", tk.END)
        self.current_file = None
        self.set_title()
        self.refresh_editor()

    def open_file(self):
        self.hide_completion()

        path = filedialog.askopenfilename(
            filetypes=[
                ("F++ files", "*.fpp"),
                ("All files", "*.*"),
            ],
            defaultextension=".fpp"
        )

        if not path:
            return

        try:
            with open(path, "r", encoding="utf-8") as f:
                text = f.read()

        except OSError as e:
            messagebox.showerror("Open Error", str(e))
            return

        self.editor.delete("1.0", tk.END)
        self.editor.insert("1.0", text)

        self.current_file = path
        self.set_title()
        self.refresh_editor()

    def save_file(self):
        if self.current_file is None:
            self.save_file_as()
            return

        self.write_file(self.current_file)

    def save_file_as(self):
        self.hide_completion()

        path = filedialog.asksaveasfilename(
            filetypes=[
                ("F++ files", "*.fpp"),
                ("All files", "*.*"),
            ],
            defaultextension=".fpp"
        )

        if not path:
            return

        self.write_file(path)

    def write_file(self, path):
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.editor.get("1.0", "end-1c"))

            self.current_file = path
            self.set_title()
            self.status.config(text=f"Saved: {path}")

        except OSError as e:
            messagebox.showerror("Save Error", str(e))

    # ---------------- run ----------------

    def run_code(self):
        if self.running:
            return

        self.hide_completion()
        self.running = True
        self.run_button.configure(state=tk.DISABLED)

        code = self.editor.get("1.0", "end-1c")

        self.clear_output()

        writer = TextWriter(self.write_output)

        old_stdout = sys.stdout
        old_stderr = sys.stderr

        sys.stdout = writer
        sys.stderr = writer

        try:
            run_source(code)
            self.status.config(text="Run finished")

        except FppError as e:
            self.write_output(str(e) + "\n")
            self.status.config(text="F++ error")

        except RecursionError:
            self.write_output("[runtime] recursion too deep\n")
            self.status.config(text="Runtime error")

        except Exception as e:
            self.write_output(f"[internal] {type(e).__name__}: {e}\n")
            self.status.config(text="Internal error")

        finally:
            sys.stdout = old_stdout
            sys.stderr = old_stderr

            self.running = False
            self.run_button.configure(state=tk.NORMAL)

    def show_about(self):
        messagebox.showinfo(
            "F++ IDE",
            "F++ IDE v0.5\n\nModern UI, line numbers, autocomplete, auto brackets."
        )


def main():
    root = tk.Tk()
    app = FppIDE(root)
    root.mainloop()


if __name__ == "__main__":
    main()