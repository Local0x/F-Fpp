import builtins
import fpp
import os as _os
import sys as _sys
import glob as _glob
import importlib as _importlib



ASSIGN_OPS = {
    "=",
    "+=",
    "-=",
    "*=",
    "/=",
    "%=",
}

CURRENT_INTERPRETER = None
LIBRARIES = {}


def register_library(name, loader):
    LIBRARIES[name] = loader


def get_current_interpreter():
    if CURRENT_INTERPRETER is None:
        raise fpp.FppError("no active F++ interpreter")

    return CURRENT_INTERPRETER


def builtin_use(args):
    if len(args) != 1:
        raise fpp.FppError("use() expects 1 argument: library name")

    name = args[0]

    if not isinstance(name, str):
        raise fpp.FppError("library name must be a string")

    loader = LIBRARIES.get(name)

    if loader is None:
        available = ", ".join(LIBRARIES.keys()) if LIBRARIES else "none"
        raise fpp.FppError(f"unknown library '{name}' (available: {available})")

    interp = get_current_interpreter()
    env = getattr(interp, "global_env", None)

    if env is None:
        raise fpp.FppError("global environment is not active")

    loader(interp, env)
    return True


# ----------------------------------------
# Lexer patch: +=, -=, *=, /=, %=
# ----------------------------------------

_orig_tokenize = fpp.Lexer.tokenize


def patched_tokenize(self):
    tokens = _orig_tokenize(self)
    out = []
    i = 0
    n = len(tokens)

    while i < n:
        tok = tokens[i]

        if (
            tok.type == "OP"
            and tok.value in ("+", "-", "*", "/", "%")
            and i + 1 < n
        ):
            nxt = tokens[i + 1]

            if nxt.type == "OP" and nxt.value == "=":
                out.append(fpp.Token("OP", tok.value + "=", tok.line))
                i += 2
                continue

        out.append(tok)
        i += 1

    return out


fpp.Lexer.tokenize = patched_tokenize


# ----------------------------------------
# Parser patch: assignment ops
# ----------------------------------------

def patched_looks_like_assignment(self):
    i = self.pos + 1

    if i >= len(self.tokens):
        return False

    tok = self.tokens[i]

    if tok.type == "OP" and tok.value in ASSIGN_OPS:
        return True

    if tok.type != "OP" or tok.value != "[":
        return False

    while i < len(self.tokens) and self.tokens[i].type == "OP" and self.tokens[i].value == "[":
        depth = 0

        while i < len(self.tokens):
            t = self.tokens[i]

            if t.type == "OP" and t.value == "[":
                depth += 1
                i += 1

            elif t.type == "OP" and t.value == "]":
                depth -= 1
                i += 1

                if depth == 0:
                    break

            else:
                i += 1

        if depth != 0:
            return False

    return (
        i < len(self.tokens)
        and self.tokens[i].type == "OP"
        and self.tokens[i].value in ASSIGN_OPS
    )


fpp.Parser.looks_like_assignment = patched_looks_like_assignment


def patched_assign_statement(self):
    target = self.parse_target()

    tok = self.peek()

    if tok.type == "OP" and tok.value in ASSIGN_OPS:
        self.advance()
        op = tok.value
    else:
        self.expect("OP", "=")
        op = "="

    value = self.expression()
    self.expect("OP", ";")

    if op == "=":
        value_node = value
    else:
        value_node = {
            "type": "binary",
            "op": op[:-1],
            "left": target,
            "right": value,
        }

    return {
        "type": "assign",
        "target": target,
        "value": value_node,
    }


fpp.Parser.assign_statement = patched_assign_statement


# ----------------------------------------
# Parser patch: anonymous functions
# ----------------------------------------

_orig_primary = fpp.Parser.primary


def patched_primary(self):
    tok = self.peek()

    if tok.type == "KEYWORD" and tok.value == "func":
        self.advance()

        self.expect("OP", "(")

        params = []

        if not self.check("OP", ")"):
            params.append(self.expect("IDENT").value)

            while self.match_op(","):
                params.append(self.expect("IDENT").value)

        self.expect("OP", ")")

        body = self.block_statement()

        return {
            "type": "func_expr",
            "params": params,
            "body": body,
        }

    return _orig_primary(self)


fpp.Parser.primary = patched_primary


# ----------------------------------------
# Interpreter patch: anonymous functions
# ----------------------------------------

_orig_eval = fpp.Interpreter.eval


def patched_eval(self, node, env):
    if isinstance(node, dict) and node.get("type") == "func_expr":
        return fpp.Function("<lambda>", node["params"], node["body"], env)

    return _orig_eval(self, node, env)


fpp.Interpreter.eval = patched_eval


# ----------------------------------------
# use / import
# ----------------------------------------

_orig_make_global_env = fpp.make_global_env


def patched_make_global_env():
    env = _orig_make_global_env()
    env.define("use", builtin_use)
    env.define("import", builtin_use)
    return env


fpp.make_global_env = patched_make_global_env


def patched_run(self, program):
    global CURRENT_INTERPRETER

    env = fpp.make_global_env()
    self.global_env = env

    old = CURRENT_INTERPRETER
    CURRENT_INTERPRETER = self

    try:
        self.exec_statements(program["body"], env)

    except fpp.ReturnSignal:
        pass

    except fpp.BreakSignal:
        raise fpp.FppError("break outside loop")

    except fpp.ContinueSignal:
        raise fpp.FppError("continue outside loop")

    finally:
        CURRENT_INTERPRETER = old


fpp.Interpreter.run = patched_run


def interpreter_call_function(self, func, args):
    if isinstance(func, fpp.Function):
        if len(args) != len(func.params):
            raise fpp.FppError(
                f"function '{func.name}' expects {len(func.params)} args, got {len(args)}"
            )

        call_env = fpp.Environment(func.closure)

        for name, value in zip(func.params, args):
            call_env.define(name, value)

        try:
            self.exec_statements(func.body["body"], call_env)

        except fpp.ReturnSignal as ret:
            return ret.value

        except fpp.BreakSignal:
            raise fpp.FppError("break outside loop")

        except fpp.ContinueSignal:
            raise fpp.FppError("continue outside loop")

        return None

    if callable(func):
        return func(args)

    raise fpp.FppError("value is not callable")


fpp.Interpreter.call_function = interpreter_call_function


# ----------------------------------------
# window library extension
# ----------------------------------------

import fpp_window


def enhanced_window_loader(interp, env):
    fpp_window.load_window_library(interp, env)

    state = getattr(interp, "ui_window_state", None)

    if state is None:
        state = fpp_window.UIState()
        interp.ui_window_state = state

    try:
        import tkinter as tk
    except ImportError:
        return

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

    def safe_after_callback(callback):
        def command():
            if CURRENT_INTERPRETER is not interp:
                return

            try:
                interp.call_function(callback, [])

            except fpp.FppError as e:
                print(f"[window] {e}")

            except Exception as e:
                print(f"[window internal] {type(e).__name__}: {e}")

        return command

    def window_after(args):
        if len(args) != 2:
            raise fpp.FppError("window_after() expects 2 arguments: ms, callback")

        ms = fpp.to_int(args[0], "window_after ms")
        callback = args[1]

        if not isinstance(callback, fpp.Function) and not callable(callback):
            raise fpp.FppError("window_after() callback must be a function")

        master = ensure_master()
        return master.after(ms, safe_after_callback(callback))

    def window_cancel(args):
        if len(args) != 1:
            raise fpp.FppError("window_cancel() expects 1 argument: after id")

        if state.master is None:
            return None

        after_id = args[0]

        if not isinstance(after_id, str):
            after_id = fpp.stringify(after_id)

        try:
            state.master.after_cancel(after_id)
        except Exception:
            pass

        return None

    def window_on_close(args):
        if len(args) != 2:
            raise fpp.FppError("window_on_close() expects 2 arguments: window handle, callback")

        handle = args[0]
        callback = args[1]

        if not isinstance(handle, str):
            raise fpp.FppError("window_on_close() expects a window handle")

        if not isinstance(callback, fpp.Function) and not callable(callback):
            raise fpp.FppError("window_on_close() callback must be a function")

        info = state.widgets.get(handle)

        if info is None or info.get("kind") != "window":
            raise fpp.FppError("window_on_close() expects a window handle")

        widget = info["widget"]

        def on_close():
            if CURRENT_INTERPRETER is interp:
                try:
                    interp.call_function(callback, [])

                except fpp.FppError as e:
                    print(f"[window] {e}")

                except Exception as e:
                    print(f"[window internal] {type(e).__name__}: {e}")

            try:
                widget.destroy()
            except Exception:
                pass

            state.widgets.pop(handle, None)

            if handle in state.windows:
                state.windows.remove(handle)

        widget.protocol("WM_DELETE_WINDOW", on_close)

        return None

    env.define("window_after", window_after)
    env.define("window_cancel", window_cancel)
    env.define("window_on_close", window_on_close)

_plugin_dir = _os.path.dirname(_os.path.abspath(__file__))

if _plugin_dir not in _sys.path:
    _sys.path.insert(0, _plugin_dir)


_plugins = []

_main_plugin = _os.path.join(_plugin_dir, "fpp_plugins.py")
if _os.path.exists(_main_plugin):
    _plugins.append("fpp_plugins")

for _path in sorted(_glob.glob(_os.path.join(_plugin_dir, "fpp_plugin_*.py"))):
    _name = _os.path.splitext(_os.path.basename(_path))[0]

    if _name not in _plugins:
        _plugins.append(_name)

for _name in _plugins:
    try:
        _importlib.import_module(_name)

    except Exception as _e:
        print(f"[fpp_ext] plugin '{_name}' error: {_e}")

register_library("window", enhanced_window_loader)