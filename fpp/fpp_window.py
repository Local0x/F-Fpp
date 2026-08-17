import builtins
import fpp


try:
    import tkinter as tk
    import tkinter.messagebox as tk_messagebox
except ImportError:
    tk = None
    tk_messagebox = None


class UIState:
    def __init__(self):
        self.master = None
        self.owns_master = False
        self.next_id = 0
        self.widgets = {}
        self.windows = []


def load_window_library(interp, env):
    if tk is None:
        raise fpp.FppError("tkinter is not available")

    if getattr(interp, "ui_window_loaded", False):
        return

    interp.ui_window_loaded = True
    state = UIState()
    interp.ui_window_state = state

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

    def make_handle(kind):
        state.next_id += 1
        return f"{kind}:{state.next_id}"

    def register_widget(kind, widget):
        handle = make_handle(kind)
        state.widgets[handle] = {
            "kind": kind,
            "widget": widget,
        }
        return handle

    def remove_handle(handle):
        state.widgets.pop(handle, None)

        if handle in state.windows:
            state.windows.remove(handle)

    def destroy_handle(handle):
        info = state.widgets.get(handle)

        if info is not None:
            try:
                info["widget"].destroy()
            except Exception:
                pass

        remove_handle(handle)

    def get_info(handle, func_name):
        if not isinstance(handle, str):
            raise fpp.FppError(f"{func_name}() expects a widget handle")

        info = state.widgets.get(handle)

        if info is None:
            raise fpp.FppError("invalid widget handle")

        try:
            if not info["widget"].winfo_exists():
                remove_handle(handle)
                raise fpp.FppError("widget is closed")

        except tk.TclError:
            remove_handle(handle)
            raise fpp.FppError("widget is closed")

        return info

    def make_window_close(handle):
        def on_close():
            destroy_handle(handle)

        return on_close

    def safe_callback(callback):
        def command():
            try:
                interp.call_function(callback, [])

            except fpp.FppError as e:
                print(f"[window] {e}")

            except Exception as e:
                print(f"[window internal] {type(e).__name__}: {e}")

        return command

    def window_create(args):
        require_args("window_create", args, 3)

        title = fpp.stringify(args[0])
        width = fpp.to_int(args[1], "window width")
        height = fpp.to_int(args[2], "window height")

        master = ensure_master()

        top = tk.Toplevel(master)
        top.title(title)
        top.geometry(f"{width}x{height}")
        top.configure(bg="#000000")

        handle = register_widget("window", top)
        state.windows.append(handle)

        top.protocol("WM_DELETE_WINDOW", make_window_close(handle))

        return handle

    def window_label(args):
        require_args("window_label", args, 2)

        parent = get_info(args[0], "window_label")["widget"]
        text = fpp.stringify(args[1])

        label = tk.Label(
            parent,
            text=text,
            bg="#000000",
            fg="#ffffff",
            anchor="w",
            padx=8,
            pady=5,
            relief="flat",
            font=("Consolas", 10),
        )

        label.pack(fill="x", padx=8, pady=5)

        return register_widget("label", label)

    def window_button(args):
        require_args("window_button", args, 3)

        parent = get_info(args[0], "window_button")["widget"]
        text = fpp.stringify(args[1])
        callback = args[2]

        if not isinstance(callback, fpp.Function) and not callable(callback):
            raise fpp.FppError("window_button() callback must be a function")

        button = tk.Button(
            parent,
            text=text,
            command=safe_callback(callback),
            bg="#000000",
            fg="#ffffff",
            activebackground="#222222",
            activeforeground="#ffffff",
            relief="solid",
            bd=1,
            padx=8,
            pady=5,
            cursor="hand2",
            font=("Consolas", 10),
        )

        button.pack(fill="x", padx=8, pady=5)

        return register_widget("button", button)

    def window_entry(args):
        require_args("window_entry", args, 1)

        parent = get_info(args[0], "window_entry")["widget"]

        entry = tk.Entry(
            parent,
            bg="#000000",
            fg="#ffffff",
            insertbackground="#ffffff",
            relief="solid",
            bd=1,
            font=("Consolas", 10),
        )

        entry.pack(fill="x", padx=8, pady=5)

        return register_widget("entry", entry)

    def window_set_text(args):
        require_args("window_set_text", args, 2)

        info = get_info(args[0], "window_set_text")
        text = fpp.stringify(args[1])

        kind = info["kind"]
        widget = info["widget"]

        if kind == "window":
            widget.title(text)

        elif kind == "label" or kind == "button":
            widget.config(text=text)

        elif kind == "entry":
            widget.delete(0, tk.END)
            widget.insert(0, text)

        else:
            raise fpp.FppError("window_set_text() unsupported widget type")

        return None

    def window_get_text(args):
        require_args("window_get_text", args, 1)

        info = get_info(args[0], "window_get_text")

        kind = info["kind"]
        widget = info["widget"]

        if kind == "entry":
            return widget.get()

        if kind == "label" or kind == "button":
            return widget.cget("text")

        if kind == "window":
            return widget.title()

        raise fpp.FppError("window_get_text() unsupported widget type")

    def window_close(args):
        require_args("window_close", args, 1)

        handle = args[0]

        if not isinstance(handle, str):
            raise fpp.FppError("window_close() expects a widget handle")

        destroy_handle(handle)
        return None

    def window_quit(args):
        require_args("window_quit", args, 0)

        for handle in list(state.widgets.keys()):
            info = state.widgets.get(handle)

            if info is not None:
                try:
                    info["widget"].destroy()
                except Exception:
                    pass

        state.widgets.clear()
        state.windows.clear()

        return None

    def window_message(args):
        require_args("window_message", args, 2)

        title = fpp.stringify(args[0])
        message = fpp.stringify(args[1])

        ensure_master()

        if tk_messagebox is None:
            raise fpp.FppError("tkinter.messagebox is not available")

        tk_messagebox.showinfo(title, message, parent=state.master)

        return None

    def window_run(args):
        require_args("window_run", args, 0)

        if state.master is None:
            ensure_master()

        while True:
            live = []

            for handle in list(state.windows):
                info = state.widgets.get(handle)

                if info is None:
                    if handle in state.windows:
                        state.windows.remove(handle)
                    continue

                try:
                    if info["widget"].winfo_exists():
                        live.append(info["widget"])
                    else:
                        state.widgets.pop(handle, None)

                        if handle in state.windows:
                            state.windows.remove(handle)

                except Exception:
                    state.widgets.pop(handle, None)

                    if handle in state.windows:
                        state.windows.remove(handle)

            if not live:
                break

            state.master.wait_window(live[0])

        return None

    env.define("window_create", window_create)
    env.define("window_label", window_label)
    env.define("window_button", window_button)
    env.define("window_entry", window_entry)
    env.define("window_set_text", window_set_text)
    env.define("window_get_text", window_get_text)
    env.define("window_close", window_close)
    env.define("window_quit", window_quit)
    env.define("window_message", window_message)
    env.define("window_run", window_run)