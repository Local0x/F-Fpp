import fpp
import fpp_ext


# =========================================================
# try / catch
# =========================================================

_orig_statement = fpp.Parser.statement


def _parse_try_statement(parser):
    # try
    parser.advance()

    body = parser.block_statement()

    # catch
    parser.expect("IDENT", "catch")

    var = None

    # catch(e)
    if parser.match_op("("):
        var = parser.expect("IDENT").value
        parser.expect("OP", ")")

    # catch e
    elif parser.check("IDENT"):
        var = parser.advance().value

    handler = parser.block_statement()

    return {
        "type": "try",
        "body": body,
        "var": var,
        "handler": handler,
    }


def _patched_statement(self):
    tok = self.peek()

    if tok.type == "IDENT" and tok.value == "try":
        return _parse_try_statement(self)

    return _orig_statement(self)


fpp.Parser.statement = _patched_statement


_orig_exec_statement = fpp.Interpreter.exec_statement


def _patched_exec_statement(self, node, env):
    if isinstance(node, dict) and node.get("type") == "try":
        try:
            self.exec_statement(node["body"], env)

        except Exception as e:
            if isinstance(
                e,
                (
                    fpp.ReturnSignal,
                    fpp.BreakSignal,
                    fpp.ContinueSignal,
                ),
            ):
                raise

            message = str(e)

            handler_env = fpp.Environment(env)

            if node.get("var") is not None:
                handler_env.define(node["var"], message)

            self.exec_statement(node["handler"], handler_env)

        return

    return _orig_exec_statement(self, node, env)


fpp.Interpreter.exec_statement = _patched_exec_statement


# =========================================================
# throw / assert
# =========================================================

_orig_make_global_env = fpp.make_global_env


def _patched_make_global_env():
    env = _orig_make_global_env()

    def builtin_throw(args):
        if len(args) == 0:
            raise fpp.FppError("error")

        raise fpp.FppError(fpp.stringify(args[0]))

    def builtin_assert(args):
        if len(args) == 0:
            raise fpp.FppError("assert() expects at least 1 argument")

        if not fpp.truthy(args[0]):
            if len(args) >= 2:
                raise fpp.FppError(fpp.stringify(args[1]))

            raise fpp.FppError("assert failed")

        return True

    env.define("throw", builtin_throw)
    env.define("assert", builtin_assert)

    return env


fpp.make_global_env = _patched_make_global_env


# =========================================================
# string library
# =========================================================

def load_string_library(interp, env):
    def require_args(name, args, count):
        if len(args) != count:
            raise fpp.FppError(f"{name}() expects {count} argument(s)")

    def string_find(args):
        require_args("string_find", args, 2)

        s = fpp.stringify(args[0])
        sub = fpp.stringify(args[1])

        return s.find(sub)

    def string_replace(args):
        require_args("string_replace", args, 3)

        s = fpp.stringify(args[0])
        old = fpp.stringify(args[1])
        new = fpp.stringify(args[2])

        return s.replace(old, new)

    def string_starts(args):
        require_args("string_starts", args, 2)

        s = fpp.stringify(args[0])
        prefix = fpp.stringify(args[1])

        return s.startswith(prefix)

    def string_ends(args):
        require_args("string_ends", args, 2)

        s = fpp.stringify(args[0])
        suffix = fpp.stringify(args[1])

        return s.endswith(suffix)

    def string_substr(args):
        if len(args) not in (2, 3):
            raise fpp.FppError("string_substr() expects 2 or 3 arguments")

        s = fpp.stringify(args[0])
        start = fpp.to_int(args[1], "string_substr start")

        if start < 0:
            start = max(0, len(s) + start)

        if len(args) == 2:
            return s[start:]

        length = fpp.to_int(args[2], "string_substr length")

        if length < 0:
            raise fpp.FppError("string_substr() length must be >= 0")

        return s[start:start + length]

    def string_char_at(args):
        require_args("string_char_at", args, 2)

        s = fpp.stringify(args[0])
        index = fpp.to_int(args[1], "string_char_at index")

        if index < 0:
            index = len(s) + index

        if index < 0 or index >= len(s):
            raise fpp.FppError("string_char_at() index out of range")

        return s[index]

    def string_repeat(args):
        require_args("string_repeat", args, 2)

        s = fpp.stringify(args[0])
        count = fpp.to_int(args[1], "string_repeat count")

        if count < 0:
            raise fpp.FppError("string_repeat() count must be >= 0")

        return s * count

    def string_reverse(args):
        require_args("string_reverse", args, 1)

        s = fpp.stringify(args[0])
        return s[::-1]

    def string_format(args):
        if len(args) < 1:
            raise fpp.FppError("string_format() expects at least 1 argument")

        fmt = fpp.stringify(args[0])
        parts = fmt.split("{}")

        out = parts[0]

        for i in range(1, len(parts)):
            if i <= len(args) - 1:
                out += fpp.stringify(args[i]) + parts[i]

            else:
                out += "{}" + parts[i]

        return out

    env.define("string_find", string_find)
    env.define("string_replace", string_replace)
    env.define("string_starts", string_starts)
    env.define("string_ends", string_ends)
    env.define("string_substr", string_substr)
    env.define("string_char_at", string_char_at)
    env.define("string_repeat", string_repeat)
    env.define("string_reverse", string_reverse)
    env.define("string_format", string_format)


fpp_ext.register_library("string", load_string_library)