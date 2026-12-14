"""Check the documented component model and its official PlantUML render."""
from collections import Counter, defaultdict
from pathlib import Path
import argparse
import hashlib
import json
import re
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def parse_model(source):
    nodes, groups, provided, delegates, edges, problems = {}, {}, [], [], {}, []
    scope = []
    block = None
    for raw in source.splitlines():
        line = raw.strip()
        if block:
            if line == block:
                block = None
            continue
        if line.startswith("note "):
            block = "end note"
            continue
        if line.startswith("legend"):
            block = "endlegend"
            continue
        if not line or line in ("@startuml", "@enduml", "top to bottom direction"):
            continue
        if line.startswith(("title ", "skinparam ")):
            continue
        group = re.fullmatch(r'(rectangle|package|component) "([^"]+)" as (\w+) \{', line)
        if group:
            kind, label, alias = group.groups()
            if alias in nodes or alias in groups:
                problems.append("Duplicate alias: " + alias)
            groups[alias] = (kind, label, tuple(scope))
            scope.append(alias)
            continue
        if line == "}":
            if scope:
                scope.pop()
            else:
                problems.append("Unexpected closing brace")
            continue
        node = re.fullmatch(
            r'(actor|component|database|interface|portin|portout) "([^"]+)" as (\w+)(?: <<([^>]+)>>)?',
            line,
        )
        if node:
            kind, label, alias, stereo = node.groups()
            if alias in nodes or alias in groups:
                problems.append("Duplicate alias: " + alias)
            nodes[alias] = (kind, label, tuple(scope), stereo)
            continue
        delegate = re.fullmatch(r"(\w+) -- (\w+) : <<delegate>>", line)
        if delegate:
            delegates.append(delegate.groups())
            continue
        association = re.fullmatch(r"(\w+) -- (\w+)", line)
        if association:
            provided.append(association.groups())
            continue
        edge = re.fullmatch(r"(\w+) \.\.> (\w+) : (D\d\d)(?:\\n(I\w+))?", line)
        if edge:
            left, right, dep_id, contract = edge.groups()
            if dep_id in edges:
                problems.append("Duplicate dependency: " + dep_id)
            else:
                edges[dep_id] = (left, right, contract)
        elif re.match(r"^\w+\s*[<>=.\-]+", line):
            problems.append("Unexpected diagram edge: " + line)
        else:
            problems.append("Unexpected PlantUML statement: " + line)
    if scope or block:
        problems.append("Unclosed boundary, note or legend")
    return nodes, groups, provided, delegates, edges, problems


def alias(text):
    return {"Data Access": "DataAccess", "Identity Provider": "IdentityProvider",
            "Library API": "API", "API / LoanController": "API"}.get(text, text)


def table_rows(text, pattern, problems, kind):
    rows = {}
    for line in text.splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = [cell.strip().replace(chr(96), "") for cell in line.strip().strip("|").split("|")]
        if not cells or not re.fullmatch(pattern, cells[0]):
            continue
        key = cells[0]
        if key in rows:
            problems.append(f"Duplicate {kind}: {key}")
            continue
        if len(cells) < 3 or not cells[1] or not cells[2]:
            problems.append(f"Incomplete {kind}: {key}")
            continue
        rows[key] = cells[1:]
    return rows


def verify_model(source, spec, audit):
    nodes, groups, provided, delegates, edges, problems = parse_model(source)
    lines = [line.strip() for line in source.splitlines() if line.strip()]
    if not lines or lines[0] != "@startuml" or lines[-1] != "@enduml" or lines.count("@startuml") != 1 or lines.count("@enduml") != 1:
        problems.append("Expected exactly one complete diagram")

    # Structural criteria in spec.md: system boundary, one backend, three layers,
    # eight internal components, two boundary ports and two provided interfaces.
    expected_groups = {
        "System": ("rectangle", ()),
        "Backend": ("component", ("System",)),
        "ApiLayer": ("package", ("System", "Backend")),
        "ServiceLayer": ("package", ("System", "Backend")),
        "DataLayer": ("package", ("System", "Backend")),
    }
    actual_groups = {key: (value[0], value[2]) for key, value in groups.items()}
    if actual_groups != expected_groups:
        problems.append("System boundary or backend layers do not match documented architecture")
    expected_nodes = {
        **{name: ("actor", ()) for name in ("Reader", "Librarian", "Cataloger")},
        "IdentityProvider": ("component", ()),
        "IIdentity": ("interface", ()),
        "UI": ("component", ("System",)),
        "ILibraryAPI": ("interface", ("System",)),
        "LibraryDB": ("database", ("System",)),
        "HttpIn": ("portin", ("System", "Backend")),
        "IdentityOut": ("portout", ("System", "Backend")),
        **{name: ("component", ("System", "Backend", "ApiLayer")) for name in ("API", "AccessGuard")},
        **{name: ("component", ("System", "Backend", "ServiceLayer"))
           for name in ("CatalogService", "MemberService", "LoanService")},
        "DataAccess": ("component", ("System", "Backend", "DataLayer")),
    }
    if {key: (value[0], value[2]) for key, value in nodes.items()} != expected_nodes:
        problems.append("Component, port or interface lies outside its documented layer/boundary")
    if nodes.get("IdentityProvider", ("", "", (), ""))[3] != "external":
        problems.append("Identity Provider must be external")
    if nodes.get("HttpIn", ("", ""))[1] != "HTTP in" or nodes.get("IdentityOut", ("", ""))[1] != "Identity out":
        problems.append("Expected HTTP in and Identity out ports")
    if "Library API" not in nodes.get("API", ("", ""))[1] or "UC-05" not in nodes.get("API", ("", ""))[1]:
        problems.append("Library API must distinguish its UC-05 handler")
    if Counter(provided) != Counter([("ILibraryAPI", "HttpIn"), ("IIdentity", "IdentityProvider")]):
        problems.append("Provided lollipops belong only to the two boundary contracts")
    if Counter(delegates) != Counter([("HttpIn", "API"), ("AccessGuard", "IdentityOut")]):
        problems.append("Missing or incorrect port delegation")
    ids = {f"D{i:02d}" for i in range(1, 14)}
    if set(edges) != ids:
        problems.append("Expected exactly D01-D13")

    # Resolve a boundary port to its responsible internal component.
    # A direct dependency carries a logical contract name after the D-number.
    delegates_in = dict(delegates)
    delegates_out = {right: left for left, right in delegates}
    supplied = dict(provided)
    actual = {}
    contracts = defaultdict(lambda: (set(), set()))
    for dep_id, (left, right, label) in edges.items():
        if left not in nodes or right not in nodes:
            problems.append("Unknown endpoint: " + dep_id)
            continue
        consumer = delegates_out.get(left, left) if nodes[left][0] == "portout" else left
        if nodes[right][0] == "interface":
            contract = right
            provider = supplied.get(right)
            if provider in nodes and nodes[provider][0] == "portin":
                provider = delegates_in.get(provider)
            if label:
                problems.append("Boundary contract must use its interface: " + dep_id)
        else:
            contract, provider = label, right
            if not contract:
                problems.append("Direct dependency needs its contract label: " + dep_id)
        if not provider or not contract:
            problems.append("Unresolved provider or contract: " + dep_id)
            continue
        if provider == "LibraryDB" and consumer != "DataAccess":
            problems.append("Direct access to LibraryDB is forbidden: " + dep_id)
        actual[dep_id] = (consumer, contract, provider)
        contracts[contract][0].add(provider)
        contracts[contract][1].add(consumer)

    # Spec is the declared contract table. The code does not silently replace it.
    spec_rows = table_rows(spec, r"I\w+", problems, "spec interface")
    if set(spec_rows) != set(contracts):
        problems.append("Spec interface IDs do not match the model")
    for contract, (suppliers, consumers) in contracts.items():
        row = spec_rows.get(contract)
        if not row:
            continue
        declared = ({"Reader", "Librarian", "Cataloger"} if row[1] == "Користувачі"
                    else {alias(s.strip()) for s in row[1].split(",")})
        if suppliers != {alias(row[0])} or consumers != declared:
            problems.append("Spec provider/consumers mismatch: " + contract)

    audit_rows = table_rows(audit, r"D\d\d", problems, "audit dependency")
    if set(audit_rows) != ids:
        problems.append("Audit dependency IDs do not match diagram")
    for dep_id, (consumer, contract, provider) in actual.items():
        row = audit_rows.get(dep_id)
        if not row or row[:2] != [f"{consumer} → {contract}", provider]:
            problems.append("Audit dependency mismatch: " + dep_id)
        elif len(row) < 3 or not row[2].strip():
            problems.append("Missing origin for audit dependency: " + dep_id)

    for prefix, count in (("UC", 10), ("FR", 16), ("S", 8)):
        for i in range(1, count + 1):
            if f"{prefix}-{i:02d}" not in audit:
                problems.append(f"Missing trace: {prefix}-{i:02d}")
    for term in ("Book", "Author", "Copy", "Member", "Loan", "returned_at = NULL", "dueAt > borrowedAt",
                 "lockCopy", "rollbackTx", "getAvailability", "HTTP in", "Identity out", "D01", "D13"):
        if term not in spec:
            problems.append("Missing documented acceptance rule: " + term)
    db_label = nodes.get("LibraryDB", ("", ""))[1]
    if not all(name in db_label for name in ("Book", "Author", "Copy", "Member", "Loan")):
        problems.append("LibraryDB must show the five ER entities")
    if "Copy.available" in source:
        problems.append("Do not store Copy.available")
    if "Після успішної видачі" not in source or "доступності через ILibraryAPI" not in source:
        problems.append("Missing post-commit availability note")
    return nodes, groups, edges, problems


def verify_evidence(audit, defense, problems):
    # These are MODEL fixes, not the old checker-only commits.
    commits = re.findall(r"(?m)^\*\*Коміт моделі:\*\* .*?(?<![0-9a-f])([0-9a-f]{40})(?![0-9a-f])", audit)
    if len(commits) != 3 or len(set(commits)) != 3:
        problems.append("Provide three distinct full model-fix commit hashes in the audit")
    for sha in commits:
        if sha not in defense:
            problems.append("Defense is missing model fix: " + sha)
        if (ROOT / ".git").exists():
            files = subprocess.run(["git", "show", "--format=", "--name-only", sha],
                                   cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
            ancestor = subprocess.run(["git", "merge-base", "--is-ancestor", sha, "HEAD"],
                                      cwd=ROOT, capture_output=True)
            if files.returncode or ancestor.returncode or not {"component.puml", "spec.md"}.issubset(files.stdout.splitlines()):
                problems.append("Model fix must be in history and change component.puml and spec.md: " + sha)
    for i in range(1, 5):
        if f"ЛР{i}" not in audit or f"ЛР{i}" not in defense:
            problems.append("Previous lab not traced: " + str(i))
    if "Що я просив у AI" not in defense:
        problems.append("Missing required DEFENSE AI section")


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_svg(path, nodes, groups, edges, problems):
    try:
        root = ET.parse(path).getroot()
        if root.tag.rsplit("}", 1)[-1] != "svg":
            problems.append("Render is not an SVG")
            return
        words = " ".join("".join(el.itertext()) for el in root.iter() if el.tag.rsplit("}", 1)[-1] == "text")
        for item in [*nodes.values(), *groups.values()]:
            for part in item[1].split(r"\n"):
                if part not in words:
                    problems.append("Missing SVG label: " + part)
        # An identifier in the legend alone must not count as a rendered link.
        links = [el for el in root.iter() if el.get("class") == "link"]
        for dep_id in edges:
            found = []
            for link in links:
                labels = " ".join("".join(el.itertext()) for el in link.iter()
                                  if el.tag.rsplit("}", 1)[-1] == "text")
                if re.search(r"\b" + dep_id + r"\b", labels):
                    found.append(link)
            if len(found) != 1 or not any(el.tag.rsplit("}", 1)[-1] in ("path", "line", "polyline")
                                          for el in found[0].iter()):
                problems.append("Missing rendered dependency geometry: " + dep_id)
    except (OSError, ET.ParseError) as err:
        problems.append(f"SVG error ({path.name}): {err}")


def check_png(path, problems):
    try:
        data = path.read_bytes()
        if len(data) < 1000 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[-8:-4] != b"IEND":
            problems.append("Invalid PNG render")
        elif min(struct.unpack(">II", data[16:24])) < 300:
            problems.append("PNG render is too small")
    except (OSError, struct.error) as err:
        problems.append("PNG error: " + str(err))


def manifest_data(renderer, render_dir):
    return {"renderer": renderer, "source_sha256": sha256(ROOT / "component.puml"),
            "svg_sha256": sha256(render_dir / "component.svg"),
            "png_sha256": sha256(render_dir / "component.png")}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-only", action="store_true")
    parser.add_argument("--record-render", metavar="RENDERER")
    parser.add_argument("--compare-svg", type=Path)
    args = parser.parse_args()
    try:
        source, spec, audit, defense = (read(path) for path in ("component.puml", "spec.md", "ai/audit.md", "DEFENSE.md"))
    except OSError as err:
        print("FAIL:", err)
        return 1
    nodes, groups, edges, problems = verify_model(source, spec, audit)
    verify_evidence(audit, defense, problems)
    for path in ROOT.rglob("*.md"):
        if ".git" in path.parts:
            continue
        for target in re.findall(r"\]\(([^)\n]+)\)", path.read_text(encoding="utf-8")):
            if target.startswith(("https:", "http:", "#", "mailto:")):
                continue
            if args.source_only and "render/" in target:
                continue
            if not (path.parent / target.split("#", 1)[0]).exists():
                problems.append(f"Broken local link in {path.relative_to(ROOT)}: {target}")

    if not args.source_only:
        render_dir = ROOT / "render"
        svg = render_dir / "component.svg"
        check_svg(svg, nodes, groups, edges, problems)
        check_png(render_dir / "component.png", problems)
        if args.compare_svg:
            check_svg(args.compare_svg, nodes, groups, edges, problems)
            try:
                if ET.canonicalize(from_file=svg, strip_text=True) != ET.canonicalize(from_file=args.compare_svg, strip_text=True):
                    problems.append("Committed SVG differs from fresh render")
            except (OSError, ET.ParseError) as err:
                problems.append(f"Cannot compare SVG structures: {err}")
        if not problems and args.record_render:
            if not args.record_render.startswith("PlantUML "):
                problems.append("Only official PlantUML renders are accepted")
            else:
                (render_dir / "manifest.json").write_text(
                    json.dumps(manifest_data(args.record_render, render_dir), indent=2) + "\n",
                    encoding="utf-8", newline="\n",
                )
        try:
            stored = json.loads((render_dir / "manifest.json").read_text(encoding="utf-8"))
            if not stored.get("renderer", "").startswith("PlantUML "):
                problems.append("Render is not from official PlantUML")
            elif manifest_data(stored["renderer"], render_dir) != stored:
                problems.append("Source or render hash differs from manifest: regenerate the render")
        except (OSError, ValueError) as err:
            problems.append("Missing/invalid render manifest: " + str(err))
    if problems:
        print("FAIL")
        for problem in problems:
            print("-", problem)
        return 1
    print("PASS: boundary, 3 layers, 2 ports, 13 dependencies, traceability, 3 model-fix commits"
          + (", official SVG/PNG and source hash" if not args.source_only else " (source only)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
