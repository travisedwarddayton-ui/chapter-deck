"""Resolve and embed Microsoft Azure Public Service Icons by service name.

General + data-driven: no service is hardcoded. Given a human service name
("Azure Synapse Analytics", "Data Factory", "ADLS Gen2"), find the best-matching
icon SVG out of the ~705-icon set, strip its outer <svg> wrapper, and namespace
every gradient/clip id so the same icon (or icons sharing an id) can coexist in
one document without colour bleed.

Returns inner markup keyed by a caller-supplied slug, plus the source viewBox.
If a service has no icon in this set (e.g. Power BI / Purview live in other icon
families), resolve() returns None and the caller renders an honest text tile —
never a wrong-icon substitution. See [[feedback_ground_or_research_never_invent]].
"""
from __future__ import annotations
import pathlib, re, functools

ICON_ROOT = pathlib.Path(
    "/home/deathstar/Downloads/Azure_Public_Service_Icons_V23/Azure_Public_Service_Icons/Icons"
)
# category preference when the same icon appears in several folders
_CAT_PRIORITY = ["analytics", "databases", "storage", "ai + machine learning",
                 "integration", "compute", "containers", "networking", "security"]


def _norm(s: str) -> str:
    s = s.lower()
    s = re.sub(r"^\d+-icon-service-", "", s)          # strip "00606-icon-service-"
    s = re.sub(r"\.svg$", "", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)                  # split on -, _, (), spaces
    return " ".join(s.split())


@functools.lru_cache(maxsize=1)
def _index() -> list[tuple[str, pathlib.Path]]:
    """[(normalized-name, path)] for every icon, ordered by category priority."""
    out = []
    for p in ICON_ROOT.rglob("*.svg"):
        out.append((_norm(p.name), p))
    def keyf(item):
        cat = item[1].parent.name.lower()
        return _CAT_PRIORITY.index(cat) if cat in _CAT_PRIORITY else len(_CAT_PRIORITY)
    return sorted(out, key=keyf)


def resolve(query: str) -> pathlib.Path | None:
    """Best icon file for a service name, or None if nothing reasonable matches."""
    q = _norm(query)
    qt = set(q.split())
    idx = _index()
    # 1) exact normalized match (category priority already ordered)
    for name, path in idx:
        if name == q:
            return path
    # 2) all query tokens present in the icon name (shortest, highest-priority wins)
    cands = [(name, path) for name, path in idx if qt and qt.issubset(set(name.split()))]
    if cands:
        return min(cands, key=lambda np: len(np[0]))[1]
    # 3) token-overlap (Jaccard) fallback, require >=0.5 to avoid garbage
    best, best_score = None, 0.0
    for name, path in idx:
        nt = set(name.split())
        if not nt:
            continue
        j = len(qt & nt) / len(qt | nt)
        if j > best_score:
            best, best_score = path, j
    return best if best_score >= 0.5 else None


def embed(query: str, prefix: str) -> dict | None:
    """{'svg': inner-markup-with-namespaced-ids, 'viewBox': '0 0 18 18', 'file': name}
    or None if unresolved. `prefix` must be unique per embedded instance."""
    path = resolve(query)
    if not path:
        return None
    raw = path.read_text()
    vb = (re.search(r'viewBox="([^"]+)"', raw) or [None, "0 0 18 18"])[1]
    inner = re.sub(r"^.*?<svg[^>]*>", "", raw, count=1, flags=re.S)
    inner = re.sub(r"</svg>\s*$", "", inner, flags=re.S)
    for _id in sorted(set(re.findall(r'id="([^"]+)"', inner)), key=len, reverse=True):
        ns = f"{prefix}{_id}"
        inner = (inner.replace(f'id="{_id}"', f'id="{ns}"')
                      .replace(f"url(#{_id})", f"url(#{ns})")
                      .replace(f'href="#{_id}"', f'href="#{ns}"')
                      .replace(f'xlink:href="#{_id}"', f'xlink:href="#{ns}"'))
    return {"svg": inner.strip(), "viewBox": vb, "file": path.name}


if __name__ == "__main__":
    import sys
    for q in sys.argv[1:]:
        r = resolve(q)
        print(f"{q!r:42} -> {r.relative_to(ICON_ROOT) if r else 'UNRESOLVED'}")
