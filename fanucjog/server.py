import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

PAGE = (Path(__file__).parent / "static" / "index.html").read_bytes()


def make_handler(robot):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def reply(self, code, body, ctype="application/json"):
            data = body if isinstance(body, bytes) else body.encode()
            try:
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except (ConnectionError, OSError):
                pass

        def do_GET(self):
            if self.path == "/":
                return self.reply(200, PAGE, "text/html; charset=utf-8")
            if self.path == "/api/pos":
                try:
                    return self.reply(200, json.dumps(robot.positions()))
                except Exception as e:
                    return self.reply(502, json.dumps({"error": str(e)}))
            self.reply(404, "{}")

        def do_POST(self):
            try:
                q = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                if self.path == "/api/jog":
                    res = robot.jog(q["g"], q["mode"], q["axis"], q["step"], q["spd"])
                elif self.path == "/api/xyz":
                    res = robot.move_xyz(*q["v"], speed=q["spd"], linear=q.get("linear", False))
                elif self.path == "/api/joints":
                    res = robot.move_joints(q["g"], q["j"], speed=q["spd"])
                else:
                    return self.reply(404, "{}")
            except Exception as e:
                res = f"error: {e}"
            self.reply(200, json.dumps({"result": res}))

    return Handler


class QuietServer(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self, request, client_address):
        pass


def serve(robot, host="127.0.0.1", port=8080):
    print(f"http://{host}:{port}  (ctrl+c to stop)")
    try:
        QuietServer((host, port), make_handler(robot)).serve_forever()
    except KeyboardInterrupt:
        pass
