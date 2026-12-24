"""Compare the tables and lists in the pages with the source files.

Standard library only. It reads the source as text or as an AST and never
imports the package. Run: python3 docs/check_examples.py
"""
import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CODE = ROOT / "ovos_webui"
DOCS = ROOT / "docs"
FAILED = []


def read(path):
    return (ROOT / path).read_text(encoding="utf-8")


def load(path):
    return json.loads(read(path))


def constant(path, name):
    """The value of a module-level assignment."""
    for node in ast.parse(read(path)).body:
        if isinstance(node, (ast.Assign, ast.AnnAssign)):
            target = node.targets[0] if isinstance(node, ast.Assign) else node.target
            if getattr(target, "id", None) == name:
                value = node.value
                if isinstance(value, ast.Call):  # frozenset({...})
                    value = value.args[0]
                return value
    raise LookupError(f"{name} is not in {path}")


def table(page, header):
    """The rows of the table whose first header cell is ``header``."""
    lines = read(page).splitlines()
    for i, line in enumerate(lines):
        if line.startswith(f"| {header} |"):
            rows = []
            for row in lines[i + 2:]:
                if not row.startswith("|"):
                    return rows
                rows.append([c.strip().replace("`", "") for c in row.strip("|").split("|")])
            return rows
    raise LookupError(f"no table with the header {header!r} in {page}")


def compare(what, documented, source):
    if documented == source:
        print(f"ok   {what}: {len(source)} compared")
    else:
        FAILED.append(what)
        print(f"FAIL {what}\n  documented: {documented}\n  source:     {source}")


def none_wrong(what, checked, wrong):
    if wrong:
        FAILED.append(what)
        print(f"FAIL {what}: {wrong}")
    else:
        print(f"ok   {what}: {checked} compared")


def flags():
    out = []
    for node in ast.walk(ast.parse(read("ovos_webui/service.py"))):
        if not (isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "add_argument"):
            continue
        name = node.args[0].value
        kw = {k.arg: k.value for k in node.keywords}
        env, default = "none", "none"
        if getattr(kw.get("action"), "value", "") == "store_true":
            default = "off"
        for sub in ast.walk(kw["default"]) if "default" in kw else []:
            if isinstance(sub, ast.Call) and ast.unparse(sub.func) == "os.environ.get":
                env = sub.args[0].value
                if len(sub.args) > 1:
                    default = sub.args[1].value
        out.append([name, env, default])
    documented = [row[:3] for row in table("README.md", "Flag")]
    compare("command line flags (README.md)", sorted(documented), sorted(out))


def simple_fields():
    fields = []
    for node in ast.walk(ast.parse(read("ovos_webui/configio.py"))):
        if isinstance(node, ast.Dict):
            d = {getattr(k, "value", None): v for k, v in zip(node.keys, node.values)}
            if {"path", "label", "kind"} <= set(d):
                fields.append([d["label"].value, ".".join(ast.literal_eval(d["path"]))])
    compare("Simple tab fields (configuration.md)", table("docs/configuration.md", "Field"), fields)


def services():
    names = [ast.literal_eval(e)["name"] for e in constant("ovos_webui/health.py", "SERVICES").elts]
    en = load("ovos_webui/static/i18n/en.json")
    rows = [[en[f"service.{n}.label"], n, f"mycroft.{n}.is_ready"] for n in names]
    compare("dashboard cards (dashboard.md)", table("docs/dashboard.md", "Card"), rows)


def setup_steps():
    steps = list(ast.literal_eval(constant("ovos_webui/setupguide.py", "STEPS")))
    text = read("docs/setup.md")
    sentence = text.split("**The panel's own steps** are", 1)[1].split(". Leave out", 1)[0]
    compare("Setup step ids (setup.md)", re.findall(r"`([a-z]+)`", sentence), steps)
    numbered = re.findall(r"^\d\. \*\*", text, re.M)
    compare("Setup step list length (setup.md)", [len(numbered)], [len(steps)])


def install_targets():
    source = ast.literal_eval(constant("ovos_webui/installer.py", "DEFAULT_INSTALL_SERVICE"))
    documented = {family: row[1] for row in table("docs/plugins.md", "Family")
                  for family in row[0].split(", ")}
    compare("install targets (plugins.md)", documented, source)


def chains():
    source = [k.value for k in constant("ovos_webui/transformcfg.py", "CHAINS").keys]
    compare("transformer chains (transformers.md)",
            [row[0] for row in table("docs/transformers.md", "Chain")], source)


def languages():
    rows = table("docs/accessibility.md", "Language")
    have = sorted(p.name for p in (CODE / "static" / "i18n").glob("*.json"))
    compare("interface language files (accessibility.md)",
            sorted({r[2] for r in rows if r[2] != "none"}), have)
    wrong = [r[1] for r in rows
             if r[2] != (f"{r[1].split('-')[0]}.json" if f"{r[1].split('-')[0]}.json" in have else "none")]
    none_wrong("text file of each language (accessibility.md)", len(rows), wrong)
    rtl = re.search(r"var RTL = \{(.*?)\}", read("ovos_webui/static/app.js")).group(1)
    paragraph = read("docs/accessibility.md").split("right to left for", 1)[1].split("also when", 1)[0]
    compare("right-to-left languages (accessibility.md)",
            sorted(re.findall(r"`([a-z]+)`", paragraph)), sorted(re.findall(r"(\w+):", rtl)))


def menu():
    groups = {g["id"]: g["order"] for g in ast.literal_eval(constant("ovos_webui/pages/__init__.py", "GROUPS"))}
    rows = table("docs/pages.md", "Group")
    compare("menu groups and their order (pages.md)", {r[0]: int(r[1]) for r in rows}, groups)

    pages = {}
    en = load("ovos_webui/static/i18n/en.json")
    for init in sorted((CODE / "pages").glob("*/__init__.py")):
        d = constant(init.relative_to(ROOT), "PAGE")
        d = {k.value: v for k, v in zip(d.keys, d.values)}
        title = ast.literal_eval(d["title"])
        pages.setdefault(d["group"].value, set()).add((en.get(title["key"], title["label"]), d["order"].value))
    providers = []
    for path in sorted((CODE / "bundled").glob("*/controlpanel.json")):
        page = load(path.relative_to(ROOT))
        if path.parent.name.startswith("ovos-media-provider-"):
            providers.append(page["order"])
            continue
        strings = load(sorted(path.parent.glob("locale/en*/controlpanel.json"))[0].relative_to(ROOT))
        title = strings[page["title"]]
        pages.setdefault(page["group"], set()).add((title, page["order"]))
    short = {"Mark-1": "Mark-1 faceplate"}
    pages = {g: {(short.get(t, t), o) for t, o in v} for g, v in pages.items()}
    documented = {r[0]: {(name.strip(), int(order)) for name, order
                         in re.findall(r"([A-Z][^,(]*?) (\d+)(?=,| \(|$)", r[3])}
                  for r in rows if r[0] != "library" and r[3]}
    compare("pages of each group (pages.md)",
            {g: sorted(v) for g, v in documented.items()}, {g: sorted(v) for g, v in pages.items()})
    library = next(r[3] for r in rows if r[0] == "library")
    compare("media provider orders (pages.md)",
            [int(n) for n in re.findall(r"\d+", library)], [min(providers), max(providers)])


def providers():
    have = sorted(p.name.removeprefix("ovos-media-provider-")
                  for p in (CODE / "bundled").glob("ovos-media-provider-*"))
    labels = {"bandcamp": "Bandcamp", "local": "local files", "mass": "Music Assistant", "news": "news",
              "pyradios": "pyradios", "somafm": "SomaFM", "soundcloud": "SoundCloud", "spotify": "Spotify",
              "tunein": "TuneIn", "youtube": "YouTube", "youtube-music": "YouTube Music"}
    for page in ("docs/media.md", "docs/controlpanel-json.md"):
        text = " ".join(read(page).split())
        missing = [n for n in have if n not in labels or labels[n] not in text]
        none_wrong(f"media provider pages ({Path(page).name})", len(have), missing)


def block_types():
    headings = re.search(r"^## Blocks$(.*?)^## Actions$", read("docs/controlpanel-json.md"), re.M | re.S).group(1)
    compare("block types (controlpanel-json.md)",
            sorted(re.findall(r"^### (\w+)$", headings, re.M)),
            sorted(ast.literal_eval(constant("ovos_webui/described.py", "BLOCKS"))))


def core_pages():
    section = read("docs/pages.md").split("## The core pages", 1)[1].split("Everything else", 1)[0]
    names = {"sign in": None, "Dashboard": "dashboard", "Settings": "settings", "Plugins": "plugins",
             "Skills": "skills", "Backup": "backup", "About": "about", "Control panel": "panel"}
    listed = [re.sub(r" \(.*", "", n) for n in re.findall(r"^- (.+)$", section, re.M)]
    compare("core pages (pages.md)", sorted(names[n] for n in listed if names[n]),
            sorted(ast.literal_eval(constant("ovos_webui/pages/__init__.py", "CORE"))))


def navigation():
    order = [name for name in re.findall(r"^\| \[[^]]+\]\(([a-z0-9-]+\.md)\)", read("docs/index.md"), re.M)]
    have = sorted(p.name for p in DOCS.glob("*.md") if p.name != "index.md")
    compare("pages listed in index.md", sorted(order), have)
    wrong = []
    for i, name in enumerate(order):
        links = re.findall(r"\]\(([a-z0-9-]+\.md)\)", read(f"docs/{name}").rstrip().splitlines()[-1])
        want = order[max(i - 1, 0):i] + ["index.md"] + order[i + 1:i + 2]
        if links != want:
            wrong.append(f"{name}: {links}, expected {want}")
    none_wrong("page footers follow index.md", len(order), wrong)


def main():
    for check in (flags, simple_fields, services, setup_steps, install_targets, chains, languages, menu,
                  providers, block_types, core_pages, navigation):
        check()
    print(f"{len(FAILED)} difference(s)")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
