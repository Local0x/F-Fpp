import math


class FppError(Exception):
    pass


class ReturnSignal(Exception):
    def __init__(self, value):
        super().__init__("return")
        self.value = value


class BreakSignal(Exception):
    def __init__(self):
        super().__init__("break")


class ContinueSignal(Exception):
    def __init__(self):
        super().__init__("continue")


class Token:
    __slots__ = ("type", "value", "line")

    def __init__(self, type_, value, line):
        self.type = type_
        self.value = value
        self.line = line


class Lexer:
    KEYWORDS = {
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
    }

    SINGLE = set("+-*/%(){}[]:;,")

    def __init__(self, text):
        self.text = text
        self.pos = 0
        self.line = 1

    def error(self, message):
        raise FppError(f"[lexer:{self.line}] {message}")

    def peek(self, offset=0):
        p = self.pos + offset
        if p < len(self.text):
            return self.text[p]
        return None

    def advance(self):
        if self.pos >= len(self.text):
            return None

        ch = self.text[self.pos]
        self.pos += 1

        if ch == "\n":
            self.line += 1

        return ch

    def skip(self):
        while True:
            ch = self.peek()
            if ch is None:
                break

            if ch in " \t\r\n":
                self.advance()
            elif ch == "/" and self.peek(1) == "/":
                while self.peek() is not None and self.peek() != "\n":
                    self.advance()
            else:
                break

    def number(self):
        start = self.pos
        dot = False

        while True:
            ch = self.peek()
            if ch is None:
                break

            if ch.isdigit():
                self.advance()
            elif ch == ".":
                if dot:
                    self.error("too many dots in number")
                dot = True
                self.advance()
            else:
                break

        text = self.text[start:self.pos]

        if text == ".":
            self.error("invalid number")

        if dot:
            return Token("NUMBER", float(text), self.line)

        return Token("NUMBER", int(text), self.line)

    def identifier(self):
        start = self.pos

        while True:
            ch = self.peek()
            if ch is None:
                break

            if ch.isalnum() or ch == "_":
                self.advance()
            else:
                break

        word = self.text[start:self.pos]

        if word in self.KEYWORDS:
            return Token("KEYWORD", word, self.line)

        return Token("IDENT", word, self.line)

    def string(self):
        self.advance()
        chars = []

        while True:
            ch = self.advance()

            if ch is None:
                self.error("unterminated string")

            if ch == '"':
                break

            if ch == "\\":
                esc = self.advance()

                if esc is None:
                    self.error("unterminated escape")

                if esc == "n":
                    chars.append("\n")
                elif esc == "t":
                    chars.append("\t")
                elif esc == "r":
                    chars.append("\r")
                elif esc == "0":
                    chars.append("\0")
                elif esc == '"':
                    chars.append('"')
                elif esc == "\\":
                    chars.append("\\")
                else:
                    self.error(f"bad escape \\{esc}")
            else:
                chars.append(ch)

        return Token("STRING", "".join(chars), self.line)

    def tokenize(self):
        tokens = []

        while True:
            self.skip()
            ch = self.peek()

            if ch is None:
                break

            line = self.line
            nxt = self.peek(1)

            if ch.isdigit() or (ch == "." and nxt is not None and nxt.isdigit()):
                tokens.append(self.number())

            elif ch.isalpha() or ch == "_":
                tokens.append(self.identifier())

            elif ch == '"':
                tokens.append(self.string())

            elif ch == "=":
                self.advance()
                if self.peek() == "=":
                    self.advance()
                    tokens.append(Token("OP", "==", line))
                else:
                    tokens.append(Token("OP", "=", line))

            elif ch == "!":
                self.advance()
                if self.peek() == "=":
                    self.advance()
                    tokens.append(Token("OP", "!=", line))
                else:
                    tokens.append(Token("KEYWORD", "not", line))

            elif ch == "<":
                self.advance()
                if self.peek() == "=":
                    self.advance()
                    tokens.append(Token("OP", "<=", line))
                else:
                    tokens.append(Token("OP", "<", line))

            elif ch == ">":
                self.advance()
                if self.peek() == "=":
                    self.advance()
                    tokens.append(Token("OP", ">=", line))
                else:
                    tokens.append(Token("OP", ">", line))

            elif ch in self.SINGLE:
                self.advance()
                tokens.append(Token("OP", ch, line))

            else:
                self.error(f"unexpected character {ch!r}")

        tokens.append(Token("EOF", None, self.line))
        return tokens


class Parser:
    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0

    def peek(self):
        return self.tokens[self.pos]

    def advance(self):
        tok = self.tokens[self.pos]
        if tok.type != "EOF":
            self.pos += 1
        return tok

    def check(self, type_, value=None):
        tok = self.peek()
        if tok.type != type_:
            return False
        return value is None or tok.value == value

    def match(self, type_, value=None):
        if self.check(type_, value):
            return self.advance()
        return None

    def match_op(self, *values):
        tok = self.peek()
        if tok.type == "OP" and tok.value in values:
            return self.advance()
        return None

    def match_keyword(self, *values):
        tok = self.peek()
        if tok.type == "KEYWORD" and tok.value in values:
            return self.advance()
        return None

    def expect(self, type_, value=None):
        if self.check(type_, value):
            return self.advance()

        tok = self.peek()
        got = tok.value if tok.value is not None else tok.type
        expected = value if value is not None else type_

        raise FppError(f"[parser:{tok.line}] expected {expected}, got {got!r}")

    def parse(self):
        body = []

        while not self.check("EOF"):
            body.append(self.statement())

        return {"type": "program", "body": body}

    def statement(self):
        tok = self.peek()

        if tok.type == "KEYWORD":
            if tok.value == "let":
                return self.let_statement()
            if tok.value == "if":
                return self.if_statement()
            if tok.value == "while":
                return self.while_statement()
            if tok.value == "for":
                return self.for_statement()
            if tok.value == "func":
                return self.func_statement()
            if tok.value == "return":
                return self.return_statement()
            if tok.value == "print":
                return self.print_statement()
            if tok.value == "break":
                return self.break_statement()
            if tok.value == "continue":
                return self.continue_statement()

        if tok.type == "IDENT" and self.looks_like_assignment():
            return self.assign_statement()

        if tok.type == "OP" and tok.value == "{":
            return self.block_statement()

        return self.expr_statement()

    def looks_like_assignment(self):
        i = self.pos + 1

        if i >= len(self.tokens):
            return False

        tok = self.tokens[i]

        if tok.type == "OP" and tok.value == "=":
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

        return i < len(self.tokens) and self.tokens[i].type == "OP" and self.tokens[i].value == "="

    def let_statement(self):
        self.expect("KEYWORD", "let")
        name = self.expect("IDENT").value
        self.expect("OP", "=")
        value = self.expression()
        self.expect("OP", ";")

        return {
            "type": "let",
            "name": name,
            "value": value,
        }

    def parse_target(self):
        target = {
            "type": "var",
            "name": self.expect("IDENT").value,
        }

        while self.match_op("["):
            index = self.expression()
            self.expect("OP", "]")
            target = {
                "type": "index",
                "object": target,
                "index": index,
            }

        return target

    def assign_statement(self):
        target = self.parse_target()
        self.expect("OP", "=")
        value = self.expression()
        self.expect("OP", ";")

        return {
            "type": "assign",
            "target": target,
            "value": value,
        }

    def print_statement(self):
        self.expect("KEYWORD", "print")

        value = None
        if not self.check("OP", ";"):
            value = self.expression()

        self.expect("OP", ";")

        return {
            "type": "print",
            "value": value,
        }

    def if_statement(self):
        self.expect("KEYWORD", "if")
        cond = self.expression()
        then_branch = self.block_statement()

        else_branch = None
        if self.match_keyword("else"):
            if self.check("KEYWORD", "if"):
                else_branch = self.if_statement()
            else:
                else_branch = self.block_statement()

        return {
            "type": "if",
            "cond": cond,
            "then": then_branch,
            "else": else_branch,
        }

    def while_statement(self):
        self.expect("KEYWORD", "while")
        cond = self.expression()
        body = self.block_statement()

        return {
            "type": "while",
            "cond": cond,
            "body": body,
        }

    def for_statement(self):
        self.expect("KEYWORD", "for")
        var = self.expect("IDENT").value
        self.expect("KEYWORD", "in")
        iterable = self.expression()
        body = self.block_statement()

        return {
            "type": "for",
            "var": var,
            "iter": iterable,
            "body": body,
        }

    def func_statement(self):
        self.expect("KEYWORD", "func")
        name = self.expect("IDENT").value

        self.expect("OP", "(")
        params = []

        if not self.check("OP", ")"):
            params.append(self.expect("IDENT").value)

            while self.match_op(","):
                params.append(self.expect("IDENT").value)

        self.expect("OP", ")")
        body = self.block_statement()

        return {
            "type": "func",
            "name": name,
            "params": params,
            "body": body,
        }

    def return_statement(self):
        self.expect("KEYWORD", "return")

        value = None
        if not self.check("OP", ";"):
            value = self.expression()

        self.expect("OP", ";")

        return {
            "type": "return",
            "value": value,
        }

    def break_statement(self):
        self.expect("KEYWORD", "break")
        self.expect("OP", ";")
        return {"type": "break"}

    def continue_statement(self):
        self.expect("KEYWORD", "continue")
        self.expect("OP", ";")
        return {"type": "continue"}

    def block_statement(self):
        self.expect("OP", "{")
        body = []

        while not self.check("OP", "}") and not self.check("EOF"):
            body.append(self.statement())

        self.expect("OP", "}")

        return {
            "type": "block",
            "body": body,
        }

    def expr_statement(self):
        value = self.expression()
        self.expect("OP", ";")

        return {
            "type": "expr",
            "value": value,
        }

    def expression(self):
        return self.or_expression()

    def or_expression(self):
        left = self.and_expression()

        while self.match_keyword("or"):
            right = self.and_expression()
            left = {
                "type": "binary",
                "op": "or",
                "left": left,
                "right": right,
            }

        return left

    def and_expression(self):
        left = self.equality()

        while self.match_keyword("and"):
            right = self.equality()
            left = {
                "type": "binary",
                "op": "and",
                "left": left,
                "right": right,
            }

        return left

    def equality(self):
        left = self.relational()

        while True:
            tok = self.match_op("==", "!=")
            if tok is None:
                break

            right = self.relational()
            left = {
                "type": "binary",
                "op": tok.value,
                "left": left,
                "right": right,
            }

        return left

    def relational(self):
        left = self.additive()

        while True:
            tok = self.match_op("<", ">", "<=", ">=")
            if tok is None:
                break

            right = self.additive()
            left = {
                "type": "binary",
                "op": tok.value,
                "left": left,
                "right": right,
            }

        return left

    def additive(self):
        left = self.term()

        while True:
            tok = self.match_op("+", "-")
            if tok is None:
                break

            right = self.term()
            left = {
                "type": "binary",
                "op": tok.value,
                "left": left,
                "right": right,
            }

        return left

    def term(self):
        left = self.unary()

        while True:
            tok = self.match_op("*", "/", "%")
            if tok is None:
                break

            right = self.unary()
            left = {
                "type": "binary",
                "op": tok.value,
                "left": left,
                "right": right,
            }

        return left

    def unary(self):
        if self.match_op("-"):
            return {
                "type": "unary",
                "op": "-",
                "operand": self.unary(),
            }

        if self.match_keyword("not"):
            return {
                "type": "unary",
                "op": "not",
                "operand": self.unary(),
            }

        return self.postfix()

    def postfix(self):
        expr = self.primary()

        while True:
            if self.match_op("("):
                args = []

                if not self.check("OP", ")"):
                    args.append(self.expression())

                    while self.match_op(","):
                        args.append(self.expression())

                self.expect("OP", ")")

                expr = {
                    "type": "call",
                    "callee": expr,
                    "args": args,
                }

            elif self.match_op("["):
                index = self.expression()
                self.expect("OP", "]")
                expr = {
                    "type": "index",
                    "object": expr,
                    "index": index,
                }

            else:
                break

        return expr

    def primary(self):
        tok = self.peek()

        if tok.type == "NUMBER":
            self.advance()
            return {"type": "literal", "value": tok.value}

        if tok.type == "STRING":
            self.advance()
            return {"type": "literal", "value": tok.value}

        if tok.type == "IDENT":
            self.advance()
            return {"type": "var", "name": tok.value}

        if tok.type == "KEYWORD":
            if tok.value == "true":
                self.advance()
                return {"type": "literal", "value": True}

            if tok.value == "false":
                self.advance()
                return {"type": "literal", "value": False}

            if tok.value == "null":
                self.advance()
                return {"type": "literal", "value": None}

        if tok.type == "OP" and tok.value == "(":
            self.advance()
            expr = self.expression()
            self.expect("OP", ")")
            return expr

        if tok.type == "OP" and tok.value == "[":
            self.advance()
            elements = []

            if not self.check("OP", "]"):
                elements.append(self.expression())

                while self.match_op(","):
                    elements.append(self.expression())

            self.expect("OP", "]")

            return {
                "type": "array",
                "elements": elements,
            }

        if tok.type == "OP" and tok.value == "{":
            self.advance()
            pairs = []

            if not self.check("OP", "}"):
                key = self.expression()
                self.expect("OP", ":")
                value = self.expression()
                pairs.append({"key": key, "value": value})

                while self.match_op(","):
                    key = self.expression()
                    self.expect("OP", ":")
                    value = self.expression()
                    pairs.append({"key": key, "value": value})

            self.expect("OP", "}")

            return {
                "type": "map",
                "pairs": pairs,
            }

        raise FppError(f"[parser:{tok.line}] unexpected token {tok.value!r}")


class Function:
    __slots__ = ("name", "params", "body", "closure")

    def __init__(self, name, params, body, closure):
        self.name = name
        self.params = params
        self.body = body
        self.closure = closure


class Environment:
    __slots__ = ("vars", "parent")

    def __init__(self, parent=None):
        self.vars = {}
        self.parent = parent

    def define(self, name, value):
        self.vars[name] = value

    def get(self, name):
        env = self

        while env is not None:
            if name in env.vars:
                return env.vars[name]
            env = env.parent

        raise FppError(f"undefined variable '{name}'")

    def assign(self, name, value):
        env = self

        while env is not None:
            if name in env.vars:
                env.vars[name] = value
                return
            env = env.parent

        raise FppError(f"cannot assign to undefined variable '{name}'")


def stringify_string(value):
    s = value
    s = s.replace("\\", "\\\\")
    s = s.replace('"', '\\"')
    s = s.replace("\n", "\\n")
    s = s.replace("\r", "\\r")
    s = s.replace("\t", "\\t")
    return '"' + s + '"'


def stringify(value):
    if value is None:
        return "null"

    if value is True:
        return "true"

    if value is False:
        return "false"

    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        return str(value)

    if isinstance(value, list):
        return "[" + ", ".join(repr_value(x) for x in value) + "]"

    if isinstance(value, dict):
        items = []
        for k, v in value.items():
            items.append(stringify_string(k) + ": " + repr_value(v))
        return "{" + ", ".join(items) + "}"

    if isinstance(value, Function):
        return f"<func {value.name}>"

    if callable(value):
        return "<function>"

    return str(value)


def repr_value(value):
    if isinstance(value, str):
        return stringify_string(value)
    return stringify(value)


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def truthy(value):
    if value is None or value is False:
        return False

    if value is True:
        return True

    if is_number(value):
        return value != 0

    if isinstance(value, str):
        return len(value) > 0

    if isinstance(value, list):
        return len(value) > 0

    if isinstance(value, dict):
        return len(value) > 0

    return True


def values_equal(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return isinstance(a, bool) and isinstance(b, bool) and a == b

    if a is None or b is None:
        return a is b

    if isinstance(a, dict) and isinstance(b, dict):
        if len(a) != len(b):
            return False

        for key in a:
            if key not in b:
                return False

            if not values_equal(a[key], b[key]):
                return False

        return True

    if isinstance(a, dict) or isinstance(b, dict):
        return False

    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return False

        for i in range(len(a)):
            if not values_equal(a[i], b[i]):
                return False

        return True

    if isinstance(a, list) or isinstance(b, list):
        return False

    return a == b


def compare_values(op, left, right):
    if is_number(left) and is_number(right):
        if op == "<":
            return left < right
        if op == ">":
            return left > right
        if op == "<=":
            return left <= right
        if op == ">=":
            return left >= right

    if isinstance(left, str) and isinstance(right, str):
        if op == "<":
            return left < right
        if op == ">":
            return left > right
        if op == "<=":
            return left <= right
        if op == ">=":
            return left >= right

    raise FppError(f"bad operands for '{op}'")


def to_int(value, what="value"):
    if isinstance(value, bool):
        return 1 if value else 0

    if isinstance(value, int):
        return value

    if isinstance(value, float):
        return int(value)

    if isinstance(value, str):
        s = value.strip()

        try:
            if "." in s:
                return int(float(s))
            return int(s)
        except ValueError:
            raise FppError(f"{what} must be an integer")

    raise FppError(f"{what} must be an integer")


def to_number(value, what="value"):
    if is_number(value):
        return value

    if isinstance(value, bool):
        return 1 if value else 0

    if isinstance(value, str):
        s = value.strip()

        if s == "":
            raise FppError(f"{what} must be a number")

        try:
            return int(s)
        except ValueError:
            pass

        try:
            return float(s)
        except ValueError:
            raise FppError(f"{what} must be a number")

    raise FppError(f"{what} must be a number")


def normalize_index(index, length, what="index"):
    idx = to_int(index, what)

    if idx < 0:
        idx += length

    if idx < 0 or idx >= length:
        raise FppError("index out of range")

    return idx


def get_index(obj, index):
    if isinstance(obj, dict):
        if not isinstance(index, str):
            raise FppError("map key must be a string")

        if index not in obj:
            raise FppError(f"key '{index}' not found")

        return obj[index]

    if isinstance(obj, list):
        idx = normalize_index(index, len(obj))
        return obj[idx]

    if isinstance(obj, str):
        idx = normalize_index(index, len(obj))
        return obj[idx]

    raise FppError("cannot index this value")


def set_index(obj, index, value):
    if isinstance(obj, dict):
        if not isinstance(index, str):
            raise FppError("map key must be a string")

        obj[index] = value
        return

    if not isinstance(obj, list):
        raise FppError("only arrays support index assignment")

    idx = normalize_index(index, len(obj))
    obj[idx] = value


def require_args(name, args, count):
    if len(args) != count:
        raise FppError(f"{name}() expects {count} argument(s)")


def builtin_len(args):
    require_args("len", args, 1)

    value = args[0]

    if isinstance(value, (str, list, dict)):
        return len(value)

    raise FppError("len() expects string, array or map")


def builtin_push(args):
    require_args("push", args, 2)

    arr = args[0]
    value = args[1]

    if not isinstance(arr, list):
        raise FppError("push() expects an array")

    arr.append(value)
    return arr


def builtin_pop(args):
    if len(args) not in (1, 2):
        raise FppError("pop() expects 1 or 2 arguments")

    arr = args[0]

    if not isinstance(arr, list):
        raise FppError("pop() expects an array")

    if len(args) == 1:
        if len(arr) == 0:
            raise FppError("pop() from empty array")
        return arr.pop()

    idx = normalize_index(args[1], len(arr), "pop index")
    return arr.pop(idx)


def builtin_range(args):
    if len(args) == 1:
        start = 0
        stop = to_int(args[0], "range stop")
        step = 1
    elif len(args) == 2:
        start = to_int(args[0], "range start")
        stop = to_int(args[1], "range stop")
        step = 1
    elif len(args) == 3:
        start = to_int(args[0], "range start")
        stop = to_int(args[1], "range stop")
        step = to_int(args[2], "range step")

        if step == 0:
            raise FppError("range step cannot be zero")
    else:
        raise FppError("range() expects 1, 2 or 3 arguments")

    return list(range(start, stop, step))


def builtin_str(args):
    require_args("str", args, 1)
    return stringify(args[0])


def builtin_num(args):
    require_args("num", args, 1)
    return to_number(args[0], "num argument")


def builtin_typeof(args):
    require_args("typeof", args, 1)

    value = args[0]

    if value is None:
        return "null"

    if isinstance(value, bool):
        return "boolean"

    if is_number(value):
        return "number"

    if isinstance(value, str):
        return "string"

    if isinstance(value, list):
        return "array"

    if isinstance(value, dict):
        return "map"

    if isinstance(value, Function):
        return "function"

    if callable(value):
        return "function"

    return "unknown"


def builtin_input(args):
    if len(args) > 1:
        raise FppError("input() expects 0 or 1 argument")

    prompt = ""
    if len(args) == 1:
        prompt = stringify(args[0])

    try:
        return input(prompt)
    except EOFError:
        return None


def builtin_upper(args):
    require_args("upper", args, 1)

    if not isinstance(args[0], str):
        raise FppError("upper() expects a string")

    return args[0].upper()


def builtin_lower(args):
    require_args("lower", args, 1)

    if not isinstance(args[0], str):
        raise FppError("lower() expects a string")

    return args[0].lower()


def builtin_trim(args):
    require_args("trim", args, 1)

    if not isinstance(args[0], str):
        raise FppError("trim() expects a string")

    return args[0].strip()


def builtin_split(args):
    if len(args) not in (1, 2):
        raise FppError("split() expects 1 or 2 arguments")

    s = args[0]

    if not isinstance(s, str):
        raise FppError("split() expects a string")

    if len(args) == 1:
        return s.split()

    sep = args[1]

    if not isinstance(sep, str):
        raise FppError("split() separator must be a string")

    if sep == "":
        return list(s)

    return s.split(sep)


def builtin_join(args):
    require_args("join", args, 2)

    arr = args[0]
    sep = args[1]

    if not isinstance(arr, list):
        raise FppError("join() expects an array")

    if not isinstance(sep, str):
        raise FppError("join() separator must be a string")

    return sep.join(stringify(x) for x in arr)


def builtin_contains(args):
    require_args("contains", args, 2)

    container = args[0]
    item = args[1]

    if isinstance(container, str):
        if not isinstance(item, str):
            raise FppError("contains() expects substring for string container")
        return item in container

    if isinstance(container, list):
        for x in container:
            if values_equal(x, item):
                return True
        return False

    if isinstance(container, dict):
        if not isinstance(item, str):
            raise FppError("contains() expects string key for map container")
        return item in container

    raise FppError("contains() expects string, array or map")


def builtin_abs(args):
    require_args("abs", args, 1)

    value = args[0]

    if not is_number(value):
        raise FppError("abs() expects a number")

    return abs(value)


def builtin_floor(args):
    require_args("floor", args, 1)

    value = args[0]

    if not is_number(value):
        raise FppError("floor() expects a number")

    return math.floor(value)


def builtin_ceil(args):
    require_args("ceil", args, 1)

    value = args[0]

    if not is_number(value):
        raise FppError("ceil() expects a number")

    return math.ceil(value)


def builtin_min(args):
    if len(args) == 0:
        raise FppError("min() expects at least 1 argument")

    if len(args) == 1 and isinstance(args[0], list):
        values = args[0]
    else:
        values = args

    if len(values) == 0:
        raise FppError("min() expects non-empty array or arguments")

    best = values[0]

    for value in values[1:]:
        if compare_values("<", value, best):
            best = value

    return best


def builtin_max(args):
    if len(args) == 0:
        raise FppError("max() expects at least 1 argument")

    if len(args) == 1 and isinstance(args[0], list):
        values = args[0]
    else:
        values = args

    if len(values) == 0:
        raise FppError("max() expects non-empty array or arguments")

    best = values[0]

    for value in values[1:]:
        if compare_values(">", value, best):
            best = value

    return best


def builtin_keys(args):
    require_args("keys", args, 1)

    value = args[0]

    if not isinstance(value, dict):
        raise FppError("keys() expects a map")

    return list(value.keys())


def builtin_values(args):
    require_args("values", args, 1)

    value = args[0]

    if not isinstance(value, dict):
        raise FppError("values() expects a map")

    return list(value.values())


def builtin_has(args):
    require_args("has", args, 2)

    value = args[0]
    key = args[1]

    if not isinstance(value, dict):
        raise FppError("has() expects a map")

    if not isinstance(key, str):
        raise FppError("map key must be a string")

    return key in value


def builtin_remove(args):
    require_args("remove", args, 2)

    value = args[0]
    key = args[1]

    if not isinstance(value, dict):
        raise FppError("remove() expects a map")

    if not isinstance(key, str):
        raise FppError("map key must be a string")

    if key in value:
        del value[key]
        return True

    return False


def make_global_env():
    env = Environment()

    builtins = {
        "len": builtin_len,
        "push": builtin_push,
        "append": builtin_push,
        "pop": builtin_pop,
        "range": builtin_range,
        "str": builtin_str,
        "num": builtin_num,
        "typeof": builtin_typeof,
        "input": builtin_input,
        "upper": builtin_upper,
        "lower": builtin_lower,
        "trim": builtin_trim,
        "split": builtin_split,
        "join": builtin_join,
        "contains": builtin_contains,
        "abs": builtin_abs,
        "floor": builtin_floor,
        "ceil": builtin_ceil,
        "min": builtin_min,
        "max": builtin_max,
        "keys": builtin_keys,
        "values": builtin_values,
        "has": builtin_has,
        "remove": builtin_remove,
    }

    for name, fn in builtins.items():
        env.define(name, fn)

    return env


class Interpreter:
    def run(self, program):
        env = make_global_env()

        try:
            self.exec_statements(program["body"], env)
        except ReturnSignal:
            pass
        except BreakSignal:
            raise FppError("break outside loop")
        except ContinueSignal:
            raise FppError("continue outside loop")

    def exec_statements(self, statements, env):
        for statement in statements:
            self.exec_statement(statement, env)

    def exec_statement(self, node, env):
        t = node["type"]

        if t == "let":
            value = self.eval(node["value"], env)
            env.define(node["name"], value)

        elif t == "assign":
            value = self.eval(node["value"], env)
            self.assign_target(node["target"], value, env)

        elif t == "print":
            if node["value"] is None:
                print()
            else:
                value = self.eval(node["value"], env)
                print(stringify(value))

        elif t == "expr":
            self.eval(node["value"], env)

        elif t == "block":
            self.exec_statements(node["body"], Environment(env))

        elif t == "if":
            if truthy(self.eval(node["cond"], env)):
                self.exec_statement(node["then"], env)
            elif node["else"] is not None:
                self.exec_statement(node["else"], env)

        elif t == "while":
            while truthy(self.eval(node["cond"], env)):
                try:
                    self.exec_statement(node["body"], env)
                except BreakSignal:
                    break
                except ContinueSignal:
                    continue

        elif t == "for":
            iterable = self.eval(node["iter"], env)

            if isinstance(iterable, str):
                items = list(iterable)
            elif isinstance(iterable, list):
                items = iterable[:]
            elif isinstance(iterable, dict):
                items = list(iterable.keys())
            else:
                raise FppError("for expects array, string or map")

            for item in items:
                loop_env = Environment(env)
                loop_env.define(node["var"], item)

                try:
                    self.exec_statements(node["body"]["body"], loop_env)
                except BreakSignal:
                    break
                except ContinueSignal:
                    continue

        elif t == "func":
            function = Function(node["name"], node["params"], node["body"], env)
            env.define(node["name"], function)

        elif t == "return":
            value = None
            if node["value"] is not None:
                value = self.eval(node["value"], env)
            raise ReturnSignal(value)

        elif t == "break":
            raise BreakSignal()

        elif t == "continue":
            raise ContinueSignal()

        else:
            raise FppError(f"unknown statement type '{t}'")

    def assign_target(self, target, value, env):
        if target["type"] == "var":
            env.assign(target["name"], value)
            return

        if target["type"] == "index":
            obj = self.eval(target["object"], env)
            index = self.eval(target["index"], env)
            set_index(obj, index, value)
            return

        raise FppError("invalid assignment target")

    def eval(self, node, env):
        t = node["type"]

        if t == "literal":
            return node["value"]

        if t == "var":
            return env.get(node["name"])

        if t == "array":
            return [self.eval(x, env) for x in node["elements"]]

        if t == "map":
            result = {}

            for pair in node["pairs"]:
                key = self.eval(pair["key"], env)

                if not isinstance(key, str):
                    raise FppError("map key must be a string")

                result[key] = self.eval(pair["value"], env)

            return result

        if t == "index":
            obj = self.eval(node["object"], env)
            index = self.eval(node["index"], env)
            return get_index(obj, index)

        if t == "unary":
            value = self.eval(node["operand"], env)

            if node["op"] == "-":
                if not is_number(value):
                    raise FppError("unary '-' expects a number")
                return -value

            if node["op"] == "not":
                return not truthy(value)

            raise FppError(f"unknown unary operator '{node['op']}'")

        if t == "binary":
            return self.binary(node, env)

        if t == "call":
            return self.call(node, env)

        raise FppError(f"unknown expression type '{t}'")

    def binary(self, node, env):
        op = node["op"]

        if op == "and":
            left = self.eval(node["left"], env)
            if not truthy(left):
                return left
            return self.eval(node["right"], env)

        if op == "or":
            left = self.eval(node["left"], env)
            if truthy(left):
                return left
            return self.eval(node["right"], env)

        left = self.eval(node["left"], env)
        right = self.eval(node["right"], env)

        if op == "+":
            if isinstance(left, dict) and isinstance(right, dict):
                merged = dict(left)
                merged.update(right)
                return merged

            if isinstance(left, list) and isinstance(right, list):
                return left + right

            if isinstance(left, str) or isinstance(right, str):
                return stringify(left) + stringify(right)

            if is_number(left) and is_number(right):
                return left + right

            raise FppError("bad operands for '+'")

        if op == "-":
            if not is_number(left) or not is_number(right):
                raise FppError("bad operands for '-'")
            return left - right

        if op == "*":
            if not is_number(left) or not is_number(right):
                raise FppError("bad operands for '*'")
            return left * right

        if op == "/":
            if not is_number(left) or not is_number(right):
                raise FppError("bad operands for '/'")
            if right == 0:
                raise FppError("division by zero")
            return left / right

        if op == "%":
            if not is_number(left) or not is_number(right):
                raise FppError("bad operands for '%'")
            if right == 0:
                raise FppError("modulo by zero")
            return left % right

        if op == "==":
            return values_equal(left, right)

        if op == "!=":
            return not values_equal(left, right)

        if op in ("<", ">", "<=", ">="):
            return compare_values(op, left, right)

        raise FppError(f"unknown binary operator '{op}'")

    def call(self, node, env):
        callee = self.eval(node["callee"], env)
        args = [self.eval(arg, env) for arg in node["args"]]

        if isinstance(callee, Function):
            if len(args) != len(callee.params):
                raise FppError(
                    f"function '{callee.name}' expects {len(callee.params)} args, got {len(args)}"
                )

            call_env = Environment(callee.closure)

            for name, value in zip(callee.params, args):
                call_env.define(name, value)

            try:
                self.exec_statements(callee.body["body"], call_env)
            except ReturnSignal as ret:
                return ret.value
            except BreakSignal:
                raise FppError("break outside loop")
            except ContinueSignal:
                raise FppError("continue outside loop")

            return None

        if callable(callee):
            return callee(args)

        raise FppError(f"'{stringify(callee)}' is not callable")


def run_source(text):
    tokens = Lexer(text).tokenize()
    ast = Parser(tokens).parse()
    Interpreter().run(ast)