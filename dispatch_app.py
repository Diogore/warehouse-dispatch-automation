"""Local, fictional warehouse application for automation practice."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sqlite3
from urllib.parse import parse_qs, urlencode, urlsplit

SEED = [
    ("INB-1001", "Northwind Demo", "READY"),
    ("INB-1002", "Maple Demo", "READY"),
    ("INB-1003", "Northwind Demo", "BLOCKED"),
    ("INB-1004", "Maple Demo", "DISPATCHED"),
    ("INB-1005", "Harbor Demo", "READY"),
]
CSS = """
:root{color-scheme:light;--ink:#142e40;--muted:#5b6b78;--teal:#097a76}
*{box-sizing:border-box}body{margin:0;font:16px system-ui,sans-serif;background:#f3f6f8;color:var(--ink)}
header{background:#132d40;color:white;padding:22px max(24px,calc((100vw - 1080px)/2));font-weight:700;font-size:20px}
main{max-width:1080px;margin:40px auto;padding:0 24px}h1{font-size:28px;margin:0 0 8px}
.sub{color:var(--muted);margin-top:0}.panel{background:white;border:1px solid #dae3e8;border-radius:10px;padding:20px;margin:22px 0}
form{display:flex;gap:12px;align-items:center;flex-wrap:wrap}input,button{font:inherit;padding:10px 13px;border-radius:6px;border:1px solid #b8c8d3}button{background:var(--teal);color:white;border-color:var(--teal);cursor:pointer}
table{border-collapse:collapse;width:100%;margin-top:12px}td,th{text-align:left;padding:12px;border-bottom:1px solid #e5eaee}th{color:var(--muted);font-size:14px}
.state{background:#edf4f5;font-size:13px;font-weight:700;padding:5px 8px;border-radius:5px}.notice{padding:12px;border-left:4px solid var(--teal);background:#edf9f6}
a{color:var(--teal)}.quiet{font-size:13px;color:var(--muted)}
"""

class Warehouse:
    def __init__(self, database: Path):
        self.database = database
        database.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as con:
            con.execute("""CREATE TABLE IF NOT EXISTS inbound (
                reference TEXT PRIMARY KEY, supplier TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('READY','BLOCKED','DISPATCHED')),
                dispatched_at TEXT)""")
            con.executemany(
                "INSERT OR IGNORE INTO inbound(reference,supplier,status) VALUES(?,?,?)", SEED
            )

    def connect(self):
        con = sqlite3.connect(self.database, timeout=10)
        con.row_factory = sqlite3.Row
        return con

    def find(self, reference: str):
        with self.connect() as con:
            return con.execute("SELECT * FROM inbound WHERE reference=?", (reference,)).fetchone()

    def all(self):
        with self.connect() as con:
            return con.execute("SELECT * FROM inbound ORDER BY reference").fetchall()

    def dispatch(self, reference: str) -> str:
        """Atomic conditional update prevents duplicate actions, even under parallel requests."""
        with self.connect() as con:
            changed = con.execute(
                "UPDATE inbound SET status='DISPATCHED', dispatched_at=? WHERE reference=? AND status='READY'",
                (datetime.now(timezone.utc).isoformat(), reference),
            ).rowcount
            if changed:
                return "DISPATCHED"
            row = con.execute("SELECT status FROM inbound WHERE reference=?", (reference,)).fetchone()
            return "NOT_FOUND" if row is None else ("ALREADY_DISPATCHED" if row["status"] == "DISPATCHED" else "BLOCKED")

def make_handler(db: Warehouse):
    class Handler(BaseHTTPRequestHandler):
        def respond(self, body: str, code: int = 200):
            payload = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self):
            url = urlsplit(self.path)
            if url.path != "/":
                return self.respond("Not found",404)
            q = parse_qs(url.query)
            ref = q.get("reference", [""])[0].strip().upper()
            result = q.get("result", [""])[0]
            rows = [db.find(ref)] if ref else db.all()
            rows = [r for r in rows if r is not None]
            message = {
                "DISPATCHED": "Despacho concluído.",
                "ALREADY_DISPATCHED": "Já despachado. Nenhuma ação duplicada.",
                "BLOCKED": "O recebimento está bloqueado.",
                "NOT_FOUND": "Recebimento não encontrado.",
            }.get(result, "")
            notice = f'<p id="result" data-code="{escape(result)}" class="notice">{escape(message)}</p>' if message else ""
            if ref and not rows:
                notice += '<p id="empty" class="notice">Recebimento não encontrado.</p>'
            table = ""
            for row in rows:
                r, supplier, status = map(escape, (row["reference"], row["supplier"], row["status"]))
                action = (
                    f'<form method="post" action="/dispatch"><input type="hidden" name="reference" value="{r}">'
                    f'<button data-testid="dispatch-{r}" type="submit">Despachar</button></form>'
                ) if status == "READY" else "—"
                table += f'<tr id="row-{r}" data-reference="{r}" data-status="{status}"><td>{r}</td><td>{supplier}</td><td><span class="state">{status}</span></td><td>{action}</td></tr>'
            self.respond(f"""<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
            <title>Warehouse Lab · Recebimentos</title><style>{CSS}</style><header>Warehouse Lab</header><main>
            <h1>Recebimentos e despacho</h1><p class="sub">Simulador local de portfólio. Todos os dados são fictícios.</p>
            <section class="panel"><form method="get" action="/"><label for="reference">Referência</label>
            <input id="reference" name="reference" placeholder="Ex.: INB-1001" value="{escape(ref)}">
            <button id="search" type="submit">Consultar</button><a href="/">Limpar</a></form>{notice}
            <table><thead><tr><th>Referência</th><th>Fornecedor fictício</th><th>Status</th><th>Ação</th></tr></thead><tbody>{table}</tbody></table></section>
            <p class="quiet">Ambiente exclusivamente demonstrativo · READY, BLOCKED e DISPATCHED</p></main></html>""")

        def do_POST(self):
            if urlsplit(self.path).path != "/dispatch":
                return self.respond("Not found",404)
            length = int(self.headers.get("Content-Length","0"))
            if not 0 < length <= 2048:
                return self.respond("Invalid request",400)
            form = parse_qs(self.rfile.read(length).decode("utf-8"))
            ref = form.get("reference", [""])[0].strip().upper()
            code = db.dispatch(ref)
            self.send_response(303)
            self.send_header("Location", "/?" + urlencode({"reference":ref,"result":code}))
            self.end_headers()
    return Handler

def make_server(database: Path, port: int = 8765):
    return ThreadingHTTPServer(("127.0.0.1", port), make_handler(Warehouse(database)))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--database", type=Path, default=Path("runtime/warehouse.db"))
    args = parser.parse_args()
    with make_server(args.database,args.port) as server:
        print(f"Simulador disponível em http://127.0.0.1:{args.port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass

if __name__ == "__main__":
    main()
