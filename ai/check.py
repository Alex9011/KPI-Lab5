from pathlib import Path
from collections import Counter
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
    nodes, supplied, required, errors = {}, [], {}, []
    scope = []
    for line in source.splitlines():
        line = line.strip()
        group = re.fullmatch(r'(?:rectangle|package) "[^"]+" as (\w+) \{', line)
        if group:
            scope.append(group[1])
        elif line == "}":
            if not scope:
                errors.append("Unexpected closing brace")
            else:
                scope.pop()
        else:
            node = re.fullmatch(r'(actor|component|database|interface) "([^"]+)" as (\w+)(?: <<([^>]+)>>)?', line)
            if node:
                kind, label, alias, stereo = node.groups()
                if alias in nodes:
                    errors.append("Duplicate alias: " + alias)
                nodes[alias] = (kind, label, tuple(scope), stereo)
                continue
            provided = re.fullmatch(r'(\w+) -- (\w+)', line)
            if provided:
                supplied.append(provided.groups())
                continue
            dependency = re.fullmatch(r'(\w+) \.\.> (\w+) : (D\d\d)', line)
            if dependency:
                consumer, interface, dep_id = dependency.groups()
                if dep_id in required:
                    errors.append("Duplicate dependency: " + dep_id)
                required[dep_id] = (consumer, interface)
            elif re.match(r'^\w+\s*[<>=.\-]+', line):
                errors.append("Unexpected diagram edge: " + line)
    if scope:
        errors.append("Unclosed system or backend boundary")
    return nodes, supplied, required, errors

def contracts(external):
    providers = {
        "IUserUI": "UI",
        "ILibraryAPI": "API",
        "IAuthorization": "AccessGuard",
        "ICatalog": "CatalogService",
        "IMembers": "MemberService",
        "ILoans": "LoanService",
        "ILibraryData": "DataAccess",
        "IStorage": "LibraryDB",
    }
    deps = {
        "D01": ("Reader", "IUserUI"),
        "D02": ("Librarian", "IUserUI"),
        "D03": ("Cataloger", "IUserUI"),
        "D04": ("UI", "ILibraryAPI"),
        "D05": ("API", "IAuthorization"),
        "D06": ("API", "ICatalog"),
        "D07": ("API", "IMembers"),
        "D08": ("API", "ILoans"),
        "D09": ("CatalogService", "ILibraryData"),
        "D10": ("MemberService", "ILibraryData"),
        "D11": ("LoanService", "ILibraryData"),
        "D12": ("DataAccess", "IStorage"),
    }
    if external:
        providers["IIdentity"] = "IdentityProvider"
        deps["D13"] = ("AccessGuard", "IIdentity")
    return providers, deps

def expected_nodes(external):
    expected = {
        **{name: ("actor", ()) for name in ("Reader", "Librarian", "Cataloger")},
        "UI": ("component", ("System",)),
        "LibraryDB": ("database", ("System",)),
        **{name: ("component", ("System", "Backend"))
           for name in ("API", "AccessGuard", "CatalogService", "MemberService", "LoanService", "DataAccess")},
        **{name: ("interface", ("System",)) for name in ("IUserUI", "ILibraryAPI", "IStorage")},
        **{name: ("interface", ("System", "Backend"))
           for name in ("IAuthorization", "ICatalog", "IMembers", "ILoans", "ILibraryData")},
    }
    if external:
        expected["IdentityProvider"] = ("component", ())
        expected["IIdentity"] = ("interface", ())
    return expected

def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def check_svg(path, nodes, deps, problems):
    try:
        root = ET.parse(path).getroot()
        if not root.tag.endswith("svg"):
            problems.append("Render is not an SVG")
            return
        words = " ".join("".join(el.itertext()) for el in root.iter() if el.tag.rsplit("}", 1)[-1] == "text")
        for _, label, _, _ in nodes.values():
            for part in label.split(r"\n"):
                if part not in words:
                    problems.append("Missing SVG label: " + part)
        for dep_id in deps:
            if not re.search(r"\b" + dep_id + r"\b", words):
                problems.append("Missing dependency in SVG: " + dep_id)
    except (OSError, ET.ParseError) as err:
        problems.append(f"SVG error ({path.name}): {err}")

def check_png(path, problems):
    try:
        data = path.read_bytes()
        if len(data) < 1000 or data[:8] != b"\x89PNG\r\n\x1a\n":
            problems.append("Invalid PNG render")
            return
        width, height = struct.unpack(">II", data[16:24])
        if min(width, height) < 300:
            problems.append("PNG render is too small")
    except OSError as err:
        problems.append("PNG error: " + str(err))

def manifest_data(renderer, render_dir):
    return {
        "renderer": renderer,
        "source_sha256": sha256(ROOT / "component.puml"),
        "svg_sha256": sha256(render_dir / "component.svg"),
        "png_sha256": sha256(render_dir / "component.png"),
    }

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-only", action="store_true")
    parser.add_argument("--record-render", metavar="RENDERER")
    parser.add_argument("--compare-svg", type=Path, help="Check a freshly generated SVG as well")
    args = parser.parse_args()
    problems = []
    source = read("component.puml")
    lines = [line.strip() for line in source.splitlines() if line.strip()]
    if not lines or lines[0] != "@startuml" or lines[-1] != "@enduml" or lines.count("@startuml") != 1 or lines.count("@enduml") != 1:
        problems.append("Expected exactly one complete diagram")
    nodes, provided, required, errors = parse_model(source)
    problems += errors
    external = "IdentityProvider" in nodes
    providers, deps = contracts(external)
    expected = expected_nodes(external)
    actual = {name: (item[0], item[2]) for name, item in nodes.items()}
    if actual != expected:
        problems.append("Wrong nodes or boundary placement: " + str(set(actual.items()) ^ set(expected.items())))
    if Counter(provided) != Counter(providers.items()):
        problems.append("Every interface must have exactly its declared provider")
    if required != deps:
        problems.append("Required interfaces do not match dependency contracts: " + str(set(required.items()) ^ set(deps.items())))
    if external and nodes.get("IdentityProvider", ("", "", (), ""))[3] != "external":
        problems.append("Identity Provider must be explicitly external")
    if "Після успішної видачі" not in source or "доступності через ILibraryAPI" not in source:
        problems.append("Missing post-commit availability note")
    if "Copy.available" in source:
        problems.append("Do not store Copy.available")
    if "Book, Author, Copy," not in source or "Member, Loan" not in source:
        problems.append("LibraryDB must contain all five entities")

    spec = read("spec.md")
    audit = read("ai/audit.md")
    defense = read("DEFENSE.md")
    for interface in providers:
        if not re.search(r"(?m)^\| " + interface + r" \|", spec):
            problems.append("Interface contract missing in spec: " + interface)

        rows = {}
    for line in audit.splitlines():
        if not line.lstrip().startswith("|"):
            continue

        cells = [cell.strip().replace("`", "") for cell in line.strip().strip("|").split("|")]

        if not cells or not re.fullmatch(r"D\d\d", cells[0]):
            continue

        dep_id = cells[0]

        if dep_id in rows:
            problems.append("Duplicate audit dependency: " + dep_id)
            continue

        if len(cells) < 3 or not cells[1] or not cells[2]:
            problems.append("Incomplete audit dependency: " + dep_id)
            continue

        rows[dep_id] = (cells[1], cells[2])

    if set(rows) != set(deps):
        problems.append("Audit dependency IDs do not match diagram")

    for dep_id, (consumer, interface) in deps.items():
        expected_row = (f"{consumer} → {interface}", providers[interface])

        if rows.get(dep_id) != expected_row:
            problems.append("Audit dependency mismatch: " + dep_id)
    for prefix, count in (("UC", 10), ("FR", 16), ("S", 8)):
        for i in range(1, count + 1):
            ref = f"{prefix}-{i:02d}"
            if ref not in audit:
                problems.append("Missing trace: " + ref)
    for term in ("Book", "Author", "Copy", "Member", "Loan", "returned_at = NULL", "dueAt > borrowedAt",
                 "lockCopy", "rollbackTx", "borrowedAt", "getAvailability"):
        if term not in spec:
            problems.append("Missing constraint or operation in spec: " + term)
    for i in range(1, 5):
        if f"ЛР{i}" not in spec or f"ЛР{i}" not in audit or f"ЛР{i}" not in defense:
            problems.append("Previous lab not traced: " + str(i))
    if external:
        if "IIdentity" not in audit or "IIdentity" not in spec:
            problems.append("External identity contract not documented")
    else:
        if "Зовнішній сервіс ідентифікації не вводиться" not in spec:
            problems.append("No-integration decision not documented")

    commits = re.findall(r"(?m)^\*\*Коміт:\*\* .*?(?<![0-9a-f])([0-9a-f]{40})(?![0-9a-f])", audit)
    if len(commits) != 3 or len(set(commits)) != 3:
        problems.append("Audit must provide three distinct real commit hashes")
    if (ROOT / ".git").exists():
        for sha in commits:
            result = subprocess.run(
                ["git", "show", "--format=", "--name-only", sha],
                cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace")
            if result.returncode or "component.puml" not in result.stdout or "spec.md" not in result.stdout:
                problems.append("Audit commit must contain the stated diagram and spec change: " + sha)
    for sha in commits:
        if sha not in defense:
            problems.append("Defense is missing audit commit " + sha)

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
        check_svg(render_dir / "component.svg", nodes, deps, problems)
        check_png(render_dir / "component.png", problems)
        if args.compare_svg:
            check_svg(args.compare_svg, nodes, deps, problems)

            try:
                committed_svg = ET.canonicalize(
                    from_file=render_dir / "component.svg",
                    strip_text=True
                )

                fresh_svg = ET.canonicalize(
                    from_file=args.compare_svg,
                    strip_text=True
                )

                if committed_svg != fresh_svg:
                    problems.append("Committed SVG differs from fresh render")

            except (OSError, ET.ParseError) as err:
                problems.append(f"Cannot compare SVG structures: {err}")
        if not problems and args.record_render:
            data = manifest_data(args.record_render, render_dir)
            (render_dir / "manifest.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
        try:
            stored = json.loads((render_dir / "manifest.json").read_text(encoding="utf-8"))
            if not isinstance(stored.get("renderer"), str) or not stored["renderer"]:
                problems.append("Render manifest does not identify the renderer")
            elif manifest_data(stored["renderer"], render_dir) != stored:
                problems.append("Source or render hash differs from manifest: regenerate the render")
        except (OSError, ValueError) as err:
            problems.append("Missing/invalid render manifest: " + str(err))
    if problems:
        print("FAIL")
        for problem in problems:
            print("-", problem)
        return 1
    print(f"PASS: {len([n for n in nodes.values() if n[0] in ('component', 'database') and n[2]])} internal modules, "
          f"{len(providers)} interfaces, {len(deps)} traced dependencies, 10 UC, 16 FR, 8 scenarios, "
          "system boundary, 3 audit commits, local links" + (", SVG/PNG and source hash" if not args.source_only else " (source only)"))
    return 0

if __name__ == "__main__":
    sys.exit(main())
