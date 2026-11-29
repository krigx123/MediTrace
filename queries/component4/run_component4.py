"""Runs every Component 4 query against the live databases and saves the real output.

    python run_component4.py
Environment overrides:
    MYSQL_CMD   default: mysql -h127.0.0.1 -uroot -proot -t meditrace
    MONGOSH_CMD default: mongosh meditrace --quiet   (e.g. "docker exec -i mt-mongo mongosh meditrace --quiet")
Outputs: output/<id>.txt for each query and output/results.json (used to build the Component 4 document).
"""
import json
import os
import re
import shlex
import subprocess
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "output")
MYSQL_CMD = shlex.split(os.environ.get("MYSQL_CMD", "mysql -h127.0.0.1 -uroot -proot -t meditrace"))
MONGOSH_CMD = shlex.split(os.environ.get("MONGOSH_CMD", "mongosh meditrace --quiet"))


def blocks(path, marker):
    text = open(path).read()
    parts = re.split(rf"^{re.escape(marker)} @([QM]\d+) \| (.*)$", text, flags=re.M)
    for i in range(1, len(parts), 3):
        yield parts[i], parts[i + 1].strip(), parts[i + 2].strip()


def run(cmd, stdin=None, args=()):
    p = subprocess.run(cmd + list(args), input=stdin, capture_output=True, text=True, timeout=60)
    out = (p.stdout + p.stderr).replace("mysql: [Warning] Using a password on the command line interface can be insecure.\n", "")
    return out.strip(), p.returncode


def main():
    os.makedirs(OUT, exist_ok=True)
    results = []
    for qid, title, body in blocks(os.path.join(HERE, "sql_queries.sql"), "--"):
        out, rc = run(MYSQL_CMD, stdin=body)
        results.append({"id": qid, "title": title, "lang": "sql", "query": body, "output": out, "exit_code": rc})
    for qid, title, body in blocks(os.path.join(HERE, "nosql_queries.js"), "//"):
        # wrap so that the value of the last statement is printed as JSON-like text
        lines = [l for l in body.splitlines() if l.strip()]
        out, rc = run(MONGOSH_CMD, args=["--eval", body])
        results.append({"id": qid, "title": title, "lang": "js", "query": body, "output": out, "exit_code": rc})
    for r in results:
        with open(os.path.join(OUT, r["id"] + ".txt"), "w") as fh:
            fh.write(f"{r['id']} | {r['title']}\n\n{r['query']}\n\n--- output ---\n{r['output']}\n")
        print(f"{r['id']:>4}  exit={r['exit_code']}  {r['title']}")
    json.dump({"generated_at": datetime.now().isoformat(timespec="seconds"), "results": results},
              open(os.path.join(OUT, "results.json"), "w"), indent=2)


if __name__ == "__main__":
    main()
