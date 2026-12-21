#!/usr/bin/env python3
"""Remove the CSV drag-and-drop box from index.html (logins replace it).
Usage: python3 apply-remove-csv-patch.py   (run from the repo root)
"""
import pathlib, sys

path = pathlib.Path("index.html")
if not path.exists():
    sys.exit("No index.html in this folder. cd into the repo root first.")
text = path.read_text()

start = text.find('    <p class="hint" style="margin-top:12px">Drop one BoardLib CSV')
end_marker = '    <ul class="climbers" id="climbers"></ul>'
end = text.find(end_marker)
if start == -1 or end == -1 or end < start:
    if 'id="drop"' not in text:
        print("CSV upload already removed; nothing to change.")
        sys.exit(0)
    sys.exit("Couldn't find the CSV drop block - patch manually.")

new_hint = ('    <p class="hint" style="margin-top:12px">Climbers join with the '
            '<strong>Pull my logbook</strong> form on the home page. Admins can remove a climber with the \u2715 after unlocking.</p>\n')
text = text[:start] + new_hint + text[end:]

# Make the old wiring harmless now that the drop box is gone.
old = '  function setupDrop(){\n    var d = $("#drop");\n'
if old not in text:
    sys.exit("Couldn't find setupDrop() - patch manually.")
text = text.replace(old, '  function setupDrop(){\n    var d = $("#drop");\n    if(!d) return;\n', 1)

path.write_text(text)
print("\u2713 CSV upload box removed from index.html.")
