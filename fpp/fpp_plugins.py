import os
import math
import random
import time
import json
import builtins

import fpp
import fpp_ext


# =========================================================
# 1) WINDOW EXTENSION: images, menus, file dialogs
# =========================================================

_old_window_loader = fpp_ext.LIBRARIES.get("window")


def extended_window_loader(interp, env):
    if _old_window_loader is not None:
        _old_window_loader(interp, env)

    state = getattr(interp, "ui_window_state", None)

    if state is None:
        return

    try:
        import tkinter as tk
        from tkinter import filedialog
    except ImportError:
        return

    if not hasattr(state, "images"):
        state.images = []

    def require_args(name, args, count):
        if len(args) != count:
            raise fpp.FppError(f"{name}() expects {count} argument(s)")

    def ensure_master():
        if state.master is not None:
            try:
                if state.master.winfo_exists():
                    return state.master
            except Exception:
                pass

        master = getattr(builtins, "FPP_UI_MASTER", None)

        if master is not None:
            try:
                if master.winfo_exists():
                    state.master = master
                    state.owns_master = False
                    return master
            except Exception:
                pass

        root = tk.Tk()
        root.withdraw()

        state.master = root
        state.owns_master = True

        return root

    def register_widget(kind, widget):
        state.next_id += 1
        handle = f"{kind}:{state.next_id}"

        state.widgets[handle] = {
            "kind": kind,
            "widget": widget,
        }

        return handle

    def get_info(handle, func_name):
        if not isinstance(handle, str):
            raise fpp.FppError(f"{func_name}() expects a widget handle")

        info = state.widgets.get(handle)

        if info is None:
            raise fpp.FppError("invalid widget handle")

        try:
            if not info["widget"].winfo_exists():
                state.widgets.pop(handle, None)

                if handle in state.windows:
                    state.windows.remove(handle)

                raise fpp.FppError("widget is closed")

        except tk.TclError:
            state.widgets.pop(handle, None)

            if handle in state.windows:
                state.windows.remove(handle)

            raise fpp.FppError("widget is closed")

        return info

    def safe_callback(callback):
        def command():
            if fpp_ext.CURRENT_INTERPRETER is not interp:
                return

            try:
                interp.call_function(callback, [])

            except fpp.FppError as e:
                print(f"[window] {e}")

            except Exception as e:
                print(f"[window internal] {type(e).__name__}: {e}")

        return command

    def load_photo(path):
        try:
            img = tk.PhotoImage(file=path)
        except tk.TclError as e:
            raise fpp.FppError(f"cannot load image '{path}': {e}")

        state.images.append(img)
        return img

    # ---------------- images ----------------

    def window_image(args):
        require_args("window_image", args, 2)

        parent = get_info(args[0], "window_image")["widget"]
        path = fpp.stringify(args[1])

        img = load_photo(path)

        label = tk.Label(
            parent,
            image=img,
            bg="#000000",
            relief="flat",
            padx=4,
            pady=4,
        )

        label.image = img
        label.pack(padx=6, pady=6)

        return register_widget("image", label)

    def window_button_image(args):
        require_args("window_button_image", args, 3)

        parent = get_info(args[0], "window_button_image")["widget"]
        path = fpp.stringify(args[1])
        callback = args[2]

        if not isinstance(callback, fpp.Function) and not callable(callback):
            raise fpp.FppError("window_button_image() callback must be a function")

        img = load_photo(path)

        button = tk.Button(
            parent,
            image=img,
            command=safe_callback(callback),
            bg="#000000",
            activebackground="#222222",
            relief="flat",
            bd=0,
            cursor="hand2",
        )

        button.image = img
        button.pack(padx=6, pady=6)

        return register_widget("button", button)

    def window_image_set(args):
        require_args("window_image_set", args, 2)

        info = get_info(args[0], "window_image_set")
        path = fpp.stringify(args[1])

        img = load_photo(path)

        kind = info["kind"]
        widget = info["widget"]

        if kind == "window":
            try:
                widget.iconphoto(False, img)
            except Exception as e:
                raise fpp.FppError(f"cannot set window image: {e}")

        else:
            widget.configure(image=img)
            widget.image = img

        return None

    def window_icon(args):
        require_args("window_icon", args, 2)

        info = get_info(args[0], "window_icon")

        if info["kind"] != "window":
            raise fpp.FppError("window_icon() expects a window handle")

        widget = info["widget"]
        path = fpp.stringify(args[1])

        if path.lower().endswith(".ico"):
            try:
                widget.iconbitmap(path)
            except Exception as e:
                raise fpp.FppError(f"cannot set icon '{path}': {e}")

        else:
            img = load_photo(path)

            try:
                widget.iconphoto(False, img)
            except Exception as e:
                raise fpp.FppError(f"cannot set icon '{path}': {e}")

        return None

    # ---------------- menus ----------------

    def window_menu_create(args):
        require_args("window_menu_create", args, 1)

        info = get_info(args[0], "window_menu_create")

        if info["kind"] != "window":
            raise fpp.FppError("window_menu_create() expects a window handle")

        menu = tk.Menu(
            info["widget"],
            tearoff=0,
            bg="#11151c",
            fg="#e6edf3",
            activebackground="#1a202b",
            activeforeground="#ffffff",
            relief="flat",
            borderwidth=0,
        )

        return register_widget("menu", menu)

    def window_menu_add(args):
        require_args("window_menu_add", args, 3)

        info = get_info(args[0], "window_menu_add")

        if info["kind"] != "menu":
            raise fpp.FppError("window_menu_add() expects a menu handle")

        label = fpp.stringify(args[1])
        callback = args[2]

        if not isinstance(callback, fpp.Function) and not callable(callback):
            raise fpp.FppError("window_menu_add() callback must be a function")

        info["widget"].add_command(
            label=label,
            command=safe_callback(callback),
        )

        return None

    def window_menu_add_image(args):
        require_args("window_menu_add_image", args, 4)

        info = get_info(args[0], "window_menu_add_image")

        if info["kind"] != "menu":
            raise fpp.FppError("window_menu_add_image() expects a menu handle")

        label = fpp.stringify(args[1])
        path = fpp.stringify(args[2])
        callback = args[3]

        if not isinstance(callback, fpp.Function) and not callable(callback):
            raise fpp.FppError("window_menu_add_image() callback must be a function")

        img = load_photo(path)

        info["widget"].add_command(
            label=label,
            image=img,
            compound="left",
            command=safe_callback(callback),
        )

        return None

    def window_menu_separator(args):
        require_args("window_menu_separator", args, 1)

        info = get_info(args[0], "window_menu_separator")

        if info["kind"] != "menu":
            raise fpp.FppError("window_menu_separator() expects a menu handle")

        info["widget"].add_separator()
        return None

    def window_set_menu(args):
        require_args("window_set_menu", args, 2)

        window_info = get_info(args[0], "window_set_menu")
        menu_info = get_info(args[1], "window_set_menu")

        if window_info["kind"] != "window":
            raise fpp.FppError("window_set_menu() expects a window handle")

        if menu_info["kind"] != "menu":
            raise fpp.FppError("window_set_menu() expects a menu handle")

        window_info["widget"].configure(menu=menu_info["widget"])
        return None

    # ---------------- file dialogs ----------------

    def window_open_file(args):
        if len(args) > 2:
            raise fpp.FppError("window_open_file() expects 0, 1 or 2 arguments")

        title = "Open"
        pattern = "*.*"

        if len(args) >= 1:
            title = fpp.stringify(args[0])

        if len(args) >= 2:
            pattern = fpp.stringify(args[1])

        master = ensure_master()

        try:
            path = filedialog.askopenfilename(
                parent=master,
                title=title,
                filetypes=[
                    ("Files", pattern),
                    ("All files", "*.*"),
                ],
            )

        except Exception as e:
            raise fpp.FppError(f"window_open_file() failed: {e}")

        if not path:
            return None

        return path

    def window_save_file(args):
        if len(args) > 2:
            raise fpp.FppError("window_save_file() expects 0, 1 or 2 arguments")

        title = "Save"
        pattern = "*.*"

        if len(args) >= 1:
            title = fpp.stringify(args[0])

        if len(args) >= 2:
            pattern = fpp.stringify(args[1])

        master = ensure_master()

        try:
            path = filedialog.asksaveasfilename(
                parent=master,
                title=title,
                filetypes=[
                    ("Files", pattern),
                    ("All files", "*.*"),
                ],
            )

        except Exception as e:
            raise fpp.FppError(f"window_save_file() failed: {e}")

        if not path:
            return None

        return path

    # ---------------- register ----------------

    env.define("window_image", window_image)
    env.define("window_button_image", window_button_image)
    env.define("window_image_set", window_image_set)
    env.define("window_icon", window_icon)

    env.define("window_menu_create", window_menu_create)
    env.define("window_menu_add", window_menu_add)
    env.define("window_menu_add_image", window_menu_add_image)
    env.define("window_menu_separator", window_menu_separator)
    env.define("window_set_menu", window_set_menu)

    env.define("window_open_file", window_open_file)
    env.define("window_save_file", window_save_file)


# =========================================================
# 2) FILE LIBRARY
# =========================================================

def load_file_library(interp, env):
    def file_read(args):
        if len(args) != 1:
            raise fpp.FppError("file_read() expects 1 argument")

        path = fpp.stringify(args[0])

        try:
            with open(path, "r", encoding="utf-8") as f:
                return f.read()

        except OSError as e:
            raise fpp.FppError(f"file_read() failed: {e}")

    def file_write(args):
        if len(args) != 2:
            raise fpp.FppError("file_write() expects 2 arguments")

        path = fpp.stringify(args[0])
        text = fpp.stringify(args[1])

        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)

        except OSError as e:
            raise fpp.FppError(f"file_write() failed: {e}")

        return True

    def file_append(args):
        if len(args) != 2:
            raise fpp.FppError("file_append() expects 2 arguments")

        path = fpp.stringify(args[0])
        text = fpp.stringify(args[1])

        try:
            with open(path, "a", encoding="utf-8") as f:
                f.write(text)

        except OSError as e:
            raise fpp.FppError(f"file_append() failed: {e}")

        return True

    def file_exists(args):
        if len(args) != 1:
            raise fpp.FppError("file_exists() expects 1 argument")

        path = fpp.stringify(args[0])
        return os.path.exists(path)

    def file_delete(args):
        if len(args) != 1:
            raise fpp.FppError("file_delete() expects 1 argument")

        path = fpp.stringify(args[0])

        if not os.path.exists(path):
            return False

        try:
            os.remove(path)

        except OSError as e:
            raise fpp.FppError(f"file_delete() failed: {e}")

        return True

    def file_list(args):
        if len(args) > 1:
            raise fpp.FppError("file_list() expects 0 or 1 argument")

        path = "." if len(args) == 0 else fpp.stringify(args[0])

        if not os.path.isdir(path):
            raise fpp.FppError(f"file_list() '{path}' is not a directory")

        return sorted(os.listdir(path))

    def file_join(args):
        if len(args) != 2:
            raise fpp.FppError("file_join() expects 2 arguments")

        a = fpp.stringify(args[0])
        b = fpp.stringify(args[1])

        return os.path.join(a, b)

    def file_ext(args):
        if len(args) != 1:
            raise fpp.FppError("file_ext() expects 1 argument")

        path = fpp.stringify(args[0])
        return os.path.splitext(path)[1]

    env.define("file_read", file_read)
    env.define("file_write", file_write)
    env.define("file_append", file_append)
    env.define("file_exists", file_exists)
    env.define("file_delete", file_delete)
    env.define("file_list", file_list)
    env.define("file_join", file_join)
    env.define("file_ext", file_ext)


# =========================================================
# 3) MATH LIBRARY
# =========================================================

def load_math_library(interp, env):
    env.define("math_pi", math.pi)
    env.define("math_e", math.e)

    def math_sqrt(args):
        if len(args) != 1:
            raise fpp.FppError("math_sqrt() expects 1 argument")

        x = fpp.to_number(args[0], "math_sqrt argument")

        if x < 0:
            raise fpp.FppError("math_sqrt() expects x >= 0")

        return math.sqrt(x)

    def math_pow(args):
        if len(args) != 2:
            raise fpp.FppError("math_pow() expects 2 arguments")

        x = fpp.to_number(args[0], "math_pow base")
        y = fpp.to_number(args[1], "math_pow exponent")

        try:
            return math.pow(x, y)

        except ValueError as e:
            raise fpp.FppError(f"math_pow() error: {e}")

    def math_sin(args):
        if len(args) != 1:
            raise fpp.FppError("math_sin() expects 1 argument")

        x = fpp.to_number(args[0], "math_sin argument")
        return math.sin(x)

    def math_cos(args):
        if len(args) != 1:
            raise fpp.FppError("math_cos() expects 1 argument")

        x = fpp.to_number(args[0], "math_cos argument")
        return math.cos(x)

    def math_tan(args):
        if len(args) != 1:
            raise fpp.FppError("math_tan() expects 1 argument")

        x = fpp.to_number(args[0], "math_tan argument")
        return math.tan(x)

    def math_log(args):
        if len(args) != 1:
            raise fpp.FppError("math_log() expects 1 argument")

        x = fpp.to_number(args[0], "math_log argument")

        if x <= 0:
            raise fpp.FppError("math_log() expects x > 0")

        return math.log(x)

    def math_exp(args):
        if len(args) != 1:
            raise fpp.FppError("math_exp() expects 1 argument")

        x = fpp.to_number(args[0], "math_exp argument")
        return math.exp(x)

    def math_round(args):
        if len(args) not in (1, 2):
            raise fpp.FppError("math_round() expects 1 or 2 arguments")

        x = fpp.to_number(args[0], "math_round value")

        if len(args) == 1:
            return round(x)

        digits = fpp.to_int(args[1], "math_round digits")
        return round(x, digits)

    env.define("math_sqrt", math_sqrt)
    env.define("math_pow", math_pow)
    env.define("math_sin", math_sin)
    env.define("math_cos", math_cos)
    env.define("math_tan", math_tan)
    env.define("math_log", math_log)
    env.define("math_exp", math_exp)
    env.define("math_round", math_round)


# =========================================================
# 4) RANDOM LIBRARY
# =========================================================

def load_random_library(interp, env):
    def random_int(args):
        if len(args) != 2:
            raise fpp.FppError("random_int() expects 2 arguments")

        a = fpp.to_int(args[0], "random_int min")
        b = fpp.to_int(args[1], "random_int max")

        if a > b:
            a, b = b, a

        return random.randint(a, b)

    def random_float(args):
        if len(args) != 0:
            raise fpp.FppError("random_float() expects 0 arguments")

        return random.random()

    def random_choice(args):
        if len(args) != 1:
            raise fpp.FppError("random_choice() expects 1 argument")

        value = args[0]

        if isinstance(value, list):
            if len(value) == 0:
                raise fpp.FppError("random_choice() array is empty")

            return random.choice(value)

        if isinstance(value, str):
            if len(value) == 0:
                raise fpp.FppError("random_choice() string is empty")

            return random.choice(value)

        raise fpp.FppError("random_choice() expects array or string")

    def random_shuffle(args):
        if len(args) != 1:
            raise fpp.FppError("random_shuffle() expects 1 argument")

        value = args[0]

        if not isinstance(value, list):
            raise fpp.FppError("random_shuffle() expects an array")

        random.shuffle(value)
        return value

    def random_seed(args):
        if len(args) != 1:
            raise fpp.FppError("random_seed() expects 1 argument")

        value = fpp.to_int(args[0], "random_seed value")
        random.seed(value)
        return None

    env.define("random_int", random_int)
    env.define("random_float", random_float)
    env.define("random_choice", random_choice)
    env.define("random_shuffle", random_shuffle)
    env.define("random_seed", random_seed)


# =========================================================
# 5) TIME LIBRARY
# =========================================================

def load_time_library(interp, env):
    def time_now(args):
        if len(args) != 0:
            raise fpp.FppError("time_now() expects 0 arguments")

        return time.time()

    def time_ms(args):
        if len(args) != 0:
            raise fpp.FppError("time_ms() expects 0 arguments")

        return int(time.time() * 1000)

    def time_sleep(args):
        if len(args) != 1:
            raise fpp.FppError("time_sleep() expects 1 argument")

        ms = fpp.to_int(args[0], "time_sleep ms")

        if ms > 0:
            time.sleep(ms / 1000)

        return None

    def time_date(args):
        if len(args) != 0:
            raise fpp.FppError("time_date() expects 0 arguments")

        return time.strftime("%Y-%m-%d %H:%M:%S")

    env.define("time_now", time_now)
    env.define("time_ms", time_ms)
    env.define("time_sleep", time_sleep)
    env.define("time_date", time_date)


# =========================================================
# 6) JSON LIBRARY
# =========================================================

def load_json_library(interp, env):
    def json_encode(args):
        if len(args) not in (1, 2):
            raise fpp.FppError("json_encode() expects 1 or 2 arguments")

        pretty = False

        if len(args) == 2:
            pretty = fpp.truthy(args[1])

        try:
            return json.dumps(
                args[0],
                ensure_ascii=False,
                indent=4 if pretty else None,
                default=fpp.stringify,
            )

        except Exception as e:
            raise fpp.FppError(f"json_encode() failed: {e}")

    def json_decode(args):
        if len(args) != 1:
            raise fpp.FppError("json_decode() expects 1 argument")

        if not isinstance(args[0], str):
            raise fpp.FppError("json_decode() expects a JSON string")

        try:
            return json.loads(args[0])

        except Exception as e:
            raise fpp.FppError(f"json_decode() failed: {e}")

    env.define("json_encode", json_encode)
    env.define("json_decode", json_decode)


# =========================================================
# REGISTER PLUGINS
# =========================================================

fpp_ext.register_library("window", extended_window_loader)
fpp_ext.register_library("file", load_file_library)
fpp_ext.register_library("math", load_math_library)
fpp_ext.register_library("random", load_random_library)
fpp_ext.register_library("time", load_time_library)
fpp_ext.register_library("json", load_json_library)