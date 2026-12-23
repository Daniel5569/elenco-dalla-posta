"""Un servizio compatibile OpenAI finto, in locale, che rifiuta `temperature` come i modelli che ragionano.
"vecchio" rifiuta anche json_schema, "chiuso" rifiuta tutto. Il testo dell'errore viene dalla documentazione."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class _Voce(BaseHTTPRequestHandler):
    def do_POST(self):
        corpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.ricevute.append(corpo)
        stato, d = 200, {"choices": [{"message": {"content": "{}"}}]}
        if "temperature" in corpo or corpo["model"] == "chiuso":
            stato, d = 400, {"error": {"message": "Unsupported value: 'temperature' does not support 0 with this model.",
                                       "param": "temperature", "code": "unsupported_value"}}
        elif corpo["model"] == "vecchio" and corpo.get("response_format", {}).get("type") == "json_schema":
            stato, d = 400, {"error": {"message": "response_format not supported"}}
        self.send_response(stato)
        self.end_headers()
        self.wfile.write(json.dumps(d).encode())

    def log_message(self, *_):
        pass


class ModelloFinto(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), _Voce)
        self.ricevute, self.url = [], f"http://127.0.0.1:{self.server_address[1]}/v1"

    def __enter__(self):
        threading.Thread(target=self.serve_forever, args=(0.01,), daemon=True).start()
        return self

    def __exit__(self, *_):
        self.shutdown()
        self.server_close()
