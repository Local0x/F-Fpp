import builtins

import fpp
import fpp_ext


class NetState:
    def __init__(self):
        self.sockets = {}
        self.next_id = 0
        self.verify_ssl = True


class OsState:
    def __init__(self):
        self.clipboard_root = None


# =========================================================
# NET LIBRARY
# =========================================================

def load_net_library(interp, env):
    import socket
    import ssl
    import urllib.request
    import urllib.parse
    import urllib.error
    import json as pyjson

    state = getattr(interp, "net_state", None)

    if state is None:
        state = NetState()
        interp.net_state = state

    def require_args(name, args, count):
        if len(args) != count:
            raise fpp.FppError(f"{name}() expects {count} argument(s)")

    def get_timeout(args, index, default=10.0):
        if len(args) <= index:
            return default

        return float(fpp.to_number(args[index], "timeout"))

    def ssl_context():
        if state.verify_ssl:
            return None

        return ssl._create_unverified_context()

    def do_http(method, url, data=None, headers=None, timeout=10.0):
        req = urllib.request.Request(url, data=data, method=method.upper())

        req.add_header("User-Agent", "F++/0.7")

        if headers is not None:
            if not isinstance(headers, dict):
                raise fpp.FppError("HTTP headers must be a map")

            for key, value in headers.items():
                req.add_header(fpp.stringify(key), fpp.stringify(value))

        try:
            with urllib.request.urlopen(req, timeout=timeout, context=ssl_context()) as resp:
                return resp.read()

        except urllib.error.HTTPError as e:
            try:
                body = e.read().decode("utf-8", "replace")

            except Exception:
                body = ""

            raise fpp.FppError(f"HTTP {e.code}: {body[:300]}")

        except Exception as e:
            raise fpp.FppError(f"HTTP request failed: {e}")

    def decode_bytes(data):
        return data.decode("utf-8", "replace")

    # ---------------- HTTP ----------------

    def http_get(args):
        if len(args) not in (1, 2):
            raise fpp.FppError("http_get() expects 1 or 2 arguments")

        url = fpp.stringify(args[0])
        timeout = get_timeout(args, 1)

        raw = do_http("GET", url, timeout=timeout)
        return decode_bytes(raw)

    def http_post(args):
        if len(args) not in (2, 3):
            raise fpp.FppError("http_post() expects 2 or 3 arguments")

        url = fpp.stringify(args[0])
        body = args[1]
        timeout = get_timeout(args, 2)

        headers = {}

        if isinstance(body, dict):
            data = pyjson.dumps(body, ensure_ascii=False, default=fpp.stringify).encode("utf-8")
            headers["Content-Type"] = "application/json; charset=utf-8"

        else:
            data = fpp.stringify(body).encode("utf-8")
            headers["Content-Type"] = "text/plain; charset=utf-8"

        raw = do_http("POST", url, data=data, headers=headers, timeout=timeout)
        return decode_bytes(raw)

    def http_post_json(args):
        if len(args) not in (2, 3):
            raise fpp.FppError("http_post_json() expects 2 or 3 arguments")

        url = fpp.stringify(args[0])
        value = args[1]
        timeout = get_timeout(args, 2)

        data = pyjson.dumps(value, ensure_ascii=False, default=fpp.stringify).encode("utf-8")

        headers = {
            "Content-Type": "application/json; charset=utf-8",
        }

        raw = do_http("POST", url, data=data, headers=headers, timeout=timeout)
        return decode_bytes(raw)

    def http_post_form(args):
        if len(args) not in (2, 3):
            raise fpp.FppError("http_post_form() expects 2 or 3 arguments")

        url = fpp.stringify(args[0])
        form = args[1]
        timeout = get_timeout(args, 2)

        if not isinstance(form, dict):
            raise fpp.FppError("http_post_form() expects a map")

        encoded = urllib.parse.urlencode({
            fpp.stringify(k): fpp.stringify(v)
            for k, v in form.items()
        })

        data = encoded.encode("utf-8")

        headers = {
            "Content-Type": "application/x-www-form-urlencoded; charset=utf-8",
        }

        raw = do_http("POST", url, data=data, headers=headers, timeout=timeout)
        return decode_bytes(raw)

    def http_download(args):
        if len(args) not in (2, 3):
            raise fpp.FppError("http_download() expects 2 or 3 arguments")

        url = fpp.stringify(args[0])
        path = fpp.stringify(args[1])
        timeout = get_timeout(args, 2, default=30.0)

        try:
            with urllib.request.urlopen(url, timeout=timeout, context=ssl_context()) as resp:
                total = 0

                with open(path, "wb") as f:
                    while True:
                        chunk = resp.read(65536)

                        if not chunk:
                            break

                        f.write(chunk)
                        total += len(chunk)

                return total

        except urllib.error.HTTPError as e:
            raise fpp.FppError(f"HTTP {e.code} while downloading")

        except Exception as e:
            raise fpp.FppError(f"http_download() failed: {e}")

    def http_set_verify(args):
        require_args("http_set_verify", args, 1)

        state.verify_ssl = fpp.truthy(args[0])
        return None

    # ---------------- URL ----------------

    def url_encode(args):
        require_args("url_encode", args, 1)

        return urllib.parse.quote(fpp.stringify(args[0]), safe="")

    def url_decode(args):
        require_args("url_decode", args, 1)

        return urllib.parse.unquote(fpp.stringify(args[0]))

    def url_parse(args):
        require_args("url_parse", args, 1)

        parsed = urllib.parse.urlparse(fpp.stringify(args[0]))

        port = None

        try:
            port = parsed.port

        except Exception:
            pass

        return {
            "scheme": parsed.scheme,
            "host": parsed.hostname or "",
            "port": port,
            "path": parsed.path,
            "query": parsed.query,
            "fragment": parsed.fragment,
        }

    # ---------------- TCP ----------------

    def add_socket(sock):
        state.next_id += 1
        handle = f"socket:{state.next_id}"
        state.sockets[handle] = sock
        return handle

    def get_socket(handle, func_name):
        if not isinstance(handle, str):
            raise fpp.FppError(f"{func_name}() expects socket handle")

        sock = state.sockets.get(handle)

        if sock is None:
            raise fpp.FppError("invalid socket handle")

        return sock

    def tcp_connect(args):
        if len(args) not in (2, 3):
            raise fpp.FppError("tcp_connect() expects 2 or 3 arguments")

        host = fpp.stringify(args[0])
        port = fpp.to_int(args[1], "tcp_connect port")
        timeout = get_timeout(args, 2)

        try:
            sock = socket.create_connection((host, port), timeout=timeout)

        except Exception as e:
            raise fpp.FppError(f"tcp_connect() failed: {e}")

        return add_socket(sock)

    def tcp_listen(args):
        if len(args) not in (2, 3):
            raise fpp.FppError("tcp_listen() expects 2 or 3 arguments")

        host = fpp.stringify(args[0])
        port = fpp.to_int(args[1], "tcp_listen port")
        backlog = 5

        if len(args) == 3:
            backlog = fpp.to_int(args[2], "tcp_listen backlog")

        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind((host, port))
            sock.listen(backlog)

        except Exception as e:
            raise fpp.FppError(f"tcp_listen() failed: {e}")

        return add_socket(sock)

    def tcp_accept(args):
        if len(args) not in (1, 2):
            raise fpp.FppError("tcp_accept() expects 1 or 2 arguments")

        server = get_socket(args[0], "tcp_accept")
        timeout = get_timeout(args, 1)

        try:
            if timeout > 0:
                server.settimeout(timeout)

            else:
                server.settimeout(None)

            client, addr = server.accept()
            client.settimeout(None)

            handle = add_socket(client)

            return {
                "client": handle,
                "ip": addr[0],
                "port": addr[1],
            }

        except socket.timeout:
            return None

        except Exception as e:
            raise fpp.FppError(f"tcp_accept() failed: {e}")

    def tcp_send(args):
        require_args("tcp_send", args, 2)

        sock = get_socket(args[0], "tcp_send")
        data = fpp.stringify(args[1]).encode("utf-8")

        try:
            sock.sendall(data)

        except Exception as e:
            raise fpp.FppError(f"tcp_send() failed: {e}")

        return len(data)

    def tcp_recv(args):
        if len(args) not in (1, 2, 3):
            raise fpp.FppError("tcp_recv() expects 1, 2 or 3 arguments")

        sock = get_socket(args[0], "tcp_recv")

        max_bytes = 4096
        if len(args) >= 2:
            max_bytes = fpp.to_int(args[1], "tcp_recv max bytes")

        timeout = get_timeout(args, 2)

        try:
            if timeout > 0:
                sock.settimeout(timeout)

            else:
                sock.settimeout(None)

            data = sock.recv(max_bytes)

        except socket.timeout:
            return None

        except Exception as e:
            raise fpp.FppError(f"tcp_recv() failed: {e}")

        if not data:
            return ""

        return data.decode("utf-8", "replace")

    def tcp_set_timeout(args):
        require_args("tcp_set_timeout", args, 2)

        sock = get_socket(args[0], "tcp_set_timeout")
        timeout = float(fpp.to_number(args[1], "tcp_set_timeout timeout"))

        if timeout <= 0:
            sock.settimeout(None)

        else:
            sock.settimeout(timeout)

        return None

    def tcp_close(args):
        require_args("tcp_close", args, 1)

        handle = args[0]

        if not isinstance(handle, str):
            raise fpp.FppError("tcp_close() expects socket handle")

        sock = state.sockets.pop(handle, None)

        if sock is not None:
            try:
                sock.close()

            except Exception:
                pass

        return True

    # ---------------- misc net ----------------

    def net_local_ip(args):
        require_args("net_local_ip", args, 0)

        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

            try:
                s.connect(("8.8.8.8", 80))
                ip = s.getsockname()[0]

            finally:
                s.close()

            return ip

        except Exception:
            return "127.0.0.1"

    def net_hostname(args):
        require_args("net_hostname", args, 0)
        return socket.gethostname()

    def net_lookup(args):
        require_args("net_lookup", args, 1)

        host = fpp.stringify(args[0])

        try:
            return socket.gethostbyname(host)

        except Exception as e:
            raise fpp.FppError(f"net_lookup() failed: {e}")

    # ---------------- register ----------------

    env.define("http_get", http_get)
    env.define("http_post", http_post)
    env.define("http_post_json", http_post_json)
    env.define("http_post_form", http_post_form)
    env.define("http_download", http_download)
    env.define("http_set_verify", http_set_verify)

    env.define("url_encode", url_encode)
    env.define("url_decode", url_decode)
    env.define("url_parse", url_parse)

    env.define("tcp_connect", tcp_connect)
    env.define("tcp_listen", tcp_listen)
    env.define("tcp_accept", tcp_accept)
    env.define("tcp_send", tcp_send)
    env.define("tcp_recv", tcp_recv)
    env.define("tcp_set_timeout", tcp_set_timeout)
    env.define("tcp_close", tcp_close)

    env.define("net_local_ip", net_local_ip)
    env.define("net_hostname", net_hostname)
    env.define("net_lookup", net_lookup)


# =========================================================
# OS LIBRARY
# =========================================================

def load_os_library(interp, env):
    import os
    import sys
    import time
    import platform
    import subprocess
    import tempfile
    import getpass
    import shutil

    state = getattr(interp, "os_state", None)

    if state is None:
        state = OsState()
        interp.os_state = state

    def require_args(name, args, count):
        if len(args) != count:
            raise fpp.FppError(f"{name}() expects {count} argument(s)")

    def os_name(args):
        require_args("os_name", args, 0)
        return platform.system()

    def os_arch(args):
        require_args("os_arch", args, 0)
        return platform.machine()

    def os_user(args):
        require_args("os_user", args, 0)

        try:
            return getpass.getuser()

        except Exception:
            return os.environ.get("USERNAME", os.environ.get("USER", "unknown"))

    def os_home(args):
        require_args("os_home", args, 0)
        return os.path.expanduser("~")

    def os_temp(args):
        require_args("os_temp", args, 0)
        return tempfile.gettempdir()

    def os_cwd(args):
        require_args("os_cwd", args, 0)
        return os.getcwd()

    def os_chdir(args):
        require_args("os_chdir", args, 1)

        path = fpp.stringify(args[0])

        try:
            os.chdir(path)

        except OSError as e:
            raise fpp.FppError(f"os_chdir() failed: {e}")

        return True

    def os_mkdir(args):
        require_args("os_mkdir", args, 1)

        path = fpp.stringify(args[0])

        if os.path.exists(path):
            return False

        try:
            os.mkdir(path)

        except OSError as e:
            raise fpp.FppError(f"os_mkdir() failed: {e}")

        return True

    def os_mkdirs(args):
        require_args("os_mkdirs", args, 1)

        path = fpp.stringify(args[0])

        try:
            os.makedirs(path, exist_ok=True)

        except OSError as e:
            raise fpp.FppError(f"os_mkdirs() failed: {e}")

        return True

    def os_remove_dir(args):
        require_args("os_remove_dir", args, 1)

        path = fpp.stringify(args[0])

        if not os.path.exists(path):
            return False

        try:
            shutil.rmtree(path)

        except OSError as e:
            raise fpp.FppError(f"os_remove_dir() failed: {e}")

        return True

    def os_env_get(args):
        if len(args) not in (1, 2):
            raise fpp.FppError("os_env_get() expects 1 or 2 arguments")

        name = fpp.stringify(args[0])
        value = os.environ.get(name)

        if value is None and len(args) == 2:
            return args[1]

        return value

    def os_env_set(args):
        require_args("os_env_set", args, 2)

        name = fpp.stringify(args[0])
        value = fpp.stringify(args[1])

        os.environ[name] = value
        return True

    def os_env_del(args):
        require_args("os_env_del", args, 1)

        name = fpp.stringify(args[0])

        if name in os.environ:
            del os.environ[name]
            return True

        return False

    def os_env_all(args):
        require_args("os_env_all", args, 0)
        return dict(os.environ)

    def run_command(args, func_name):
        if len(args) != 1:
            raise fpp.FppError(f"{func_name}() expects 1 argument")

        cmd = args[0]

        try:
            if isinstance(cmd, list):
                cmd_list = [fpp.stringify(x) for x in cmd]
                shell = False

            else:
                cmd_list = fpp.stringify(cmd)
                shell = True

            p = subprocess.run(
                cmd_list,
                shell=shell,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
            )

            return p

        except Exception as e:
            raise fpp.FppError(f"{func_name}() failed: {e}")

    def os_run(args):
        p = run_command(args, "os_run")

        return {
            "exit": p.returncode,
            "stdout": p.stdout,
            "stderr": p.stderr,
        }

    def os_exec(args):
        p = run_command(args, "os_exec")
        return p.stdout

    def os_open(args):
        require_args("os_open", args, 1)

        path = fpp.stringify(args[0])

        try:
            if sys.platform.startswith("win"):
                os.startfile(path)

            elif sys.platform == "darwin":
                subprocess.Popen(["open", path])

            else:
                subprocess.Popen(["xdg-open", path])

        except Exception as e:
            raise fpp.FppError(f"os_open() failed: {e}")

        return True

    def get_clip_master():
        master = getattr(builtins, "FPP_UI_MASTER", None)

        if master is not None:
            try:
                if master.winfo_exists():
                    return master

            except Exception:
                pass

        if state.clipboard_root is not None:
            try:
                if state.clipboard_root.winfo_exists():
                    return state.clipboard_root

            except Exception:
                pass

        try:
            import tkinter as tk

        except ImportError:
            raise fpp.FppError("tkinter is not available for clipboard")

        root = tk.Tk()
        root.withdraw()

        state.clipboard_root = root
        return root

    def os_clipboard_get(args):
        require_args("os_clipboard_get", args, 0)

        root = get_clip_master()

        try:
            root.update()
            return root.clipboard_get()

        except Exception:
            return ""

    def os_clipboard_set(args):
        require_args("os_clipboard_set", args, 1)

        text = fpp.stringify(args[0])
        root = get_clip_master()

        try:
            root.clipboard_clear()
            root.clipboard_append(text)
            root.update()

        except Exception as e:
            raise fpp.FppError(f"os_clipboard_set() failed: {e}")

        return True

    def os_sleep(args):
        require_args("os_sleep", args, 1)

        ms = fpp.to_int(args[0], "os_sleep ms")

        if ms > 0:
            time.sleep(ms / 1000)

        return None

    def os_beep(args):
        require_args("os_beep", args, 0)

        try:
            import winsound
            winsound.Beep(1000, 250)

        except Exception:
            print("\a")

        return None

    def os_args(args):
        require_args("os_args", args, 0)

        if len(sys.argv) > 2:
            return sys.argv[2:]

        return []

    def os_path_abs(args):
        require_args("os_path_abs", args, 1)
        return os.path.abspath(fpp.stringify(args[0]))

    def os_path_dir(args):
        require_args("os_path_dir", args, 1)
        return os.path.dirname(fpp.stringify(args[0]))

    def os_path_base(args):
        require_args("os_path_base", args, 1)
        return os.path.basename(fpp.stringify(args[0]))

    def os_path_exists(args):
        require_args("os_path_exists", args, 1)
        return os.path.exists(fpp.stringify(args[0]))

    env.define("os_name", os_name)
    env.define("os_arch", os_arch)
    env.define("os_user", os_user)
    env.define("os_home", os_home)
    env.define("os_temp", os_temp)
    env.define("os_cwd", os_cwd)
    env.define("os_chdir", os_chdir)
    env.define("os_mkdir", os_mkdir)
    env.define("os_mkdirs", os_mkdirs)
    env.define("os_remove_dir", os_remove_dir)

    env.define("os_env_get", os_env_get)
    env.define("os_env_set", os_env_set)
    env.define("os_env_del", os_env_del)
    env.define("os_env_all", os_env_all)

    env.define("os_run", os_run)
    env.define("os_exec", os_exec)
    env.define("os_open", os_open)

    env.define("os_clipboard_get", os_clipboard_get)
    env.define("os_clipboard_set", os_clipboard_set)

    env.define("os_sleep", os_sleep)
    env.define("os_beep", os_beep)
    env.define("os_args", os_args)

    env.define("os_path_abs", os_path_abs)
    env.define("os_path_dir", os_path_dir)
    env.define("os_path_base", os_path_base)
    env.define("os_path_exists", os_path_exists)


# =========================================================
# REGISTER
# =========================================================

fpp_ext.register_library("net", load_net_library)
fpp_ext.register_library("os", load_os_library)