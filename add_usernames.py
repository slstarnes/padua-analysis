"""Add reader names to a generated PADUA report without modifying the generator.

Run after analyze.py from the project root:
    python3 add_usernames.py
    python3 add_usernames.py --out output/Named.html

Or import add_usernames and call add_usernames(html_path, mapping_path) after
writing the report. The resulting HTML contains reader identities in plain text.
"""

import argparse
import csv
import json
import os
import re
import stat
import tempfile
from pathlib import Path

START = "<!-- PADUA reader labels: begin -->"
END = "<!-- PADUA reader labels: end -->"

BLOCK = r"""
<style>
#person {max-width:100%; min-width:0}
#profile, #shelf, #reader-label, button[data-u] {overflow-wrap:anywhere}
button[data-u] {white-space:normal; max-width:100%; margin-block:2px}
#reader-label {font-weight:600; color:inherit; margin:8px 0; min-height:1.6em}
</style>
<script>
(() => {
  'use strict';
  const names = __NAMES__;
  const byId = id => document.getElementById(id);
  const person = byId('person'), map = byId('map');
  if (!person || !map) return;
  function label(id) {
    if (!id) return 'All readers';
    const raw = String(id);
    const raw = String(id);
    const key = raw.replace(/^0+(?=\d)/, '');
    return Object.prototype.hasOwnProperty.call(names, key)
      ? names[key] + ' (' + raw + ')' : 'Reader ' + raw;
  }
  const bar = document.createElement('div');
  bar.id = 'reader-label';
  map.before(bar);
  function show(id) {
    const text = label(id);
    if (bar.textContent !== text) bar.textContent = text;
  }
  function refresh() {
    for (const option of person.options) {
      const text = label(option.value);
      if (option.textContent !== text) option.textContent = text;
    }
    for (const button of document.querySelectorAll('button[data-u]')) {
      const text = label(button.dataset.u);
      if (button.textContent !== text) button.textContent = text;
    }
    for (const node of map.querySelectorAll('g[data-u]')) {
      const text = label(node.dataset.u);
      node.setAttribute('aria-label', text);
      let title = node.querySelector('title');
      if (!title) {
        title = document.createElementNS('http://www.w3.org/2000/svg','title');
        node.prepend(title);
      }
      if (title.textContent !== text) title.textContent = text;
    }
    for (const el of document.querySelectorAll('#profile small')) {
      const first = el.firstChild;
      if (first && first.nodeType === 3 && !el.hasAttribute('data-reader-named')) {
        const old = first.data;
        const updated = old.replace(/^From\s+(\d+)(?=\s*·|$)/, (_, id) => 'From ' + label(id));
        if (old !== updated) {
          el.setAttribute('data-reader-named','');
          first.data = updated;
        }
      }
    }
    show(person.value);
  }
  function preview(event) {
    const node = event.target.closest('g[data-u]');
    show(node ? node.dataset.u : person.value);
  }
  map.addEventListener('pointerover', preview);
  map.addEventListener('focusin', preview);
  for (const event of ['pointerleave', 'focusout'])
    map.addEventListener(event, () => show(person.value));
  person.addEventListener('change', () => show(person.value));
  // The report redraws the SVG, profile and index on interaction.
  const watcher = new MutationObserver(() => {
    watcher.disconnect();
    refresh();
    observe();
  });
  function observe() {
    for (const el of [person, map, byId('profile'), byId('shelf')])
      if (el) watcher.observe(el, {childList:true, subtree:true});
  }
  refresh();
  observe();
})();
</script>
"""


def read_names(path):
    names = {}
    with Path(path).open(encoding="utf-8-sig", newline="") as handle:
        rows = csv.DictReader(handle)
        if not {"ID", "username"}.issubset(rows.fieldnames or []):
            raise ValueError("Expected columns username and ID")
        for row in rows:
            ident = (row["ID"] or "").strip()
            name = (row["username"] or "").strip()
            if not re.fullmatch("[0-9]+", ident) or not name:
                raise ValueError(f"Invalid ID or empty username on line {rows.line_num}")
            key = str(int(ident))
            if key in names and names[key] != name:
                raise ValueError(f"Conflicting usernames for ID {key}")
            names[key] = name
    if not names:
        raise ValueError("No usernames in mapping")
    return names


def add_usernames(html_path="output/ReadingClub.html", mapping_path="data/mapping.csv", out=None):
    source = Path(html_path)
    target = Path(out) if out else source
    if (
        target.suffix.lower() not in (".html", ".htm")
        or target.resolve() == Path(mapping_path).resolve()
    ):
        raise ValueError("Choose an HTML output file")
    html = source.read_bytes().decode("utf-8")
    if START in html or END in html:
        if html.count(START) != 1 or html.count(END) != 1 or html.index(END) < html.index(START):
            raise ValueError(
                "Incomplete reader label block. Regenerate the report before retrying."
            )
        html = html[: html.index(START)] + html[html.index(END) + len(END) :]
    required = ["person", "map", "profile", "shelf"]
    missing = [s for s in required if not re.search(r"""\bid\s*=\s*["']""" + s + r"""["']""", html)]
    if missing or "data-u" not in html:
        raise ValueError(
            "Report structure changed. Expected #person, #map, #profile, #shelf and data-u. "
            "No file changed."
        )
    names = read_names(mapping_path)
    # Include only IDs used by the report when its embedded lists are available.
    ids = set()
    for match in re.finditer(r'"lists"\s*:\s*(?=\{)', html):
        try:
            lists, _ = json.JSONDecoder().raw_decode(html, match.end())
        except ValueError:
            continue
        ids.update(str(int(i)) for i in lists if re.fullmatch("[0-9]+", i))
    if ids:
        names = {k: v for k, v in names.items() if k in ids}
        if not names:
            raise ValueError("No report IDs matched mapping.csv")
        if ids - names.keys():
            print("Keeping numeric labels for IDs:", ", ".join(sorted(ids - names.keys(), key=int)))
    payload = json.dumps(names, ensure_ascii=True, sort_keys=True).replace("<", r"\u003c")
    block = START + BLOCK.replace("__NAMES__", payload) + END
    closing = list(re.finditer(r"</body\s*>", html, re.I)) or list(
        re.finditer(r"</html\s*>", html, re.I)
    )
    position = closing[-1].start() if closing else len(html)
    result = html[:position] + block + html[position:]
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as f:
        tmp = Path(f.name)
        f.write(result.encode("utf-8"))
    try:
        if target.exists():
            tmp.chmod(stat.S_IMODE(target.stat().st_mode))
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--html", default="output/ReadingClub.html")
    parser.add_argument("--mapping", default="data/mapping.csv")
    parser.add_argument("--out", help="Write a separate named copy instead of updating --html")
    args = parser.parse_args()
    try:
        print("Report with embedded usernames:", add_usernames(args.html, args.mapping, args.out))
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
