"""CLI + tiny local web UI. python3 app.py [--json|--serve]"""
import json, sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from gauntlet import compare_mechanisms

def table():
    data = compare_mechanisms()
    lines = ["SUBNET GAUNTLET  (synthetic seeded demo, no chain data)", ""]
    for mech, rows in data.items():
        lines.append(f"Mechanism: {mech}")
        lines.append(f"  {'scenario':22} {'attacker':>9} {'top miner':>10} {'quality corr':>13}")
        for r in rows:
            lines.append(f"  {r['scenario']:22} {r['attacker_share']:9.1%} {r['honest_top_share']:10.1%} {r['quality_correlation']:13.3f}")
        lines.append("")
    lines.append("Read: Yuma clipping blunts a 30%-stake cabal; it cannot see that")
    lines.append("sybil copies are one output — the subnet scoring rule has to.")
    return "\n".join(lines)

class H(BaseHTTPRequestHandler):
    def do_GET(self):
        body = ("<!doctype html><title>Subnet Gauntlet</title>"
                "<body style='font-family:monospace;max-width:800px;margin:40px auto'>"
                "<h1>Subnet Gauntlet</h1><p>Adversarial stress tests for Bittensor "
                "incentive designs. Synthetic seeded demo.</p><pre>" + table() + "</pre>")
        self.send_response(200); self.send_header("Content-Type","text/html"); self.end_headers()
        self.wfile.write(body.encode())
    def log_message(self, *a): pass

if __name__ == "__main__":
    if "--json" in sys.argv: print(json.dumps(compare_mechanisms(), indent=2))
    elif "--serve" in sys.argv:
        print("http://127.0.0.1:8766"); HTTPServer(("127.0.0.1",8766), H).serve_forever()
    else: print(table())
