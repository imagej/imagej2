#!/bin/sh
# Render the resolved runtime dependency graph. Requires Python 3 and Graphviz.
set -eu
cd "$(dirname "$0")/.."
mise exec -- elide install
mkdir -p .dev/reports
mise exec -- elide project lock --out .dev/reports/maven-lock.json
python3 - <<'PY'
import json
from pathlib import Path

reports = Path(".dev/reports")
lock = json.loads((reports / "maven-lock.json").read_text())
graphs = lock.get("graphs", {"project": lock}).values()
with (reports / "dependency-graph.dot").open("w") as output:
    print("digraph ImageJ {", file=output)
    edges = set()
    for graph in graphs:
        runtime = {a["id"]: a for a in graph["artifacts"]
                   if {"main:compile", "main:runtime"}.intersection(a["usages"])}
        roots = graph["roots"].get("main", {})
        for root in roots.get("compile", []) + roots.get("runtime", []):
            module = ":".join(root.split(":")[:2])
            edges.add(f'"net.imagej:imagej" -> {json.dumps(module)}')
        for name, artifact in runtime.items():
            edges.add(json.dumps(name))
            for dep in artifact.get("dependencies", []):
                if dep["id"] in runtime:
                    edges.add(f'{json.dumps(name)} -> {json.dumps(dep["id"])}')
    print(*sorted(edges), sep="\n", file=output)
    print("}", file=output)
PY
dot -Tjpg .dev/reports/dependency-graph.dot -o .dev/reports/dependency-graph.jpg
