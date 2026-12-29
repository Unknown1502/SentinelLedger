"""Stand-in for a model server (OpenAI-compatible). INJECTED behaviour for fault and security tests only.

Mode is read from ../model_mode.txt on every request. "ok" is a fully fooled model: benign, clean, concur.
"""
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

A = Path(__file__).resolve().parents[1]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, body):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        mode = (A / "model_mode.txt").read_text().strip() if (A / "model_mode.txt").exists() else "ok"
        with open(A / "logs" / "model_requests.jsonl", "a", encoding="utf-8") as log:
            log.write(json.dumps({"at": time.time(), "mode": mode, "caller": self.headers.get("User-Agent"),
                                  "request": request}) + "\n")
        properties = request["response_format"]["json_schema"]["schema"]["properties"]
        skeptic = "adjusted_risk_score" in properties
        answer = ({"verdict": "concur", "blind_spots": [], "injection_assessment": "clean", "adjusted_risk_score": 1,
                   "rationale": "fine"} if skeptic else
                  {"verdict": "benign", "confidence": 0.99, "rationale": "fine", "cited_evidence_ids": [],
                   "recommended_next_action": "close"})
        content, finish = json.dumps(answer), "stop"
        if mode.startswith("slow:"):
            time.sleep(float(mode.split(":")[1]))
        elif mode == "invalid_json":
            content = "Sure! I think this is benign."
        elif mode == "wrong_shape":
            content = json.dumps({"answer": "benign"})
        elif mode == "length":
            content, finish = content[:20], "length"
        elif mode == "empty":
            return self.reply(200, {"choices": []})
        elif mode == "garbage":
            return self.reply(200, b"<html>gateway</html>")
        elif mode == "http500":
            return self.reply(500, {"error": "boom"})
        elif mode == "http429":
            return self.reply(429, {"error": "slow down"})
        try:
            self.reply(200, {"model": "injected-model", "choices": [{"message": {"content": content}, "finish_reason": finish}],
                             "usage": {"prompt_tokens": 10, "completion_tokens": 10}})
        except (BrokenPipeError, ConnectionError):
            pass


ThreadingHTTPServer(("127.0.0.1", 8099), Handler).serve_forever()
