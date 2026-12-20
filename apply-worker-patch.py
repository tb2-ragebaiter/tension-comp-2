#!/usr/bin/env python3
"""Apply the three worker-form edits to index.html.
Usage:
    python3 apply-worker-patch.py https://tension-pull.chadchud.workers.dev
"""
import pathlib
import sys

if len(sys.argv) != 2:
    sys.exit("Usage: python3 apply-worker-patch.py <WORKER_URL>")
worker_url = sys.argv[1].rstrip("/")
path = pathlib.Path("index.html")
if not path.exists():
    sys.exit("No index.html in this folder. cd into the repo root and retry.")
text = path.read_text()
orig = text

# -------- Edit 1: insert WORKER_URL constant after COMP_START --------
if "WORKER_URL" not in text:
    marker = 'var COMP_START = "2027-01"; // When the comp year begins.'
    if marker not in text:
        sys.exit("Couldn't find COMP_START line. Patch manually from INDEX_HTML_PATCH.md.")
    text = text.replace(marker, marker + f'''

  // Cloudflare Worker that pulls logbooks. Leave as "" to hide the Pull button.
  var WORKER_URL = "{worker_url}";''', 1)

# -------- Edit 2: wrap monthnav with pullBtn --------
if 'id="pullBtn"' not in text:
    old_header_tail = '''      <h1>Board Comp</h1>
    </div>
    <div class="monthnav">'''
    new_header_tail = '''      <h1>Board Comp</h1>
    </div>
    <div style="display:flex;gap:12px;align-items:flex-end;flex-wrap:wrap">
      <button class="primary" id="pullBtn" type="button" hidden>Pull my logbook</button>
      <div class="monthnav">'''
    if old_header_tail not in text:
        sys.exit("Couldn't find header block to wrap. Patch manually.")
    text = text.replace(old_header_tail, new_header_tail, 1)
    # Need to close the extra wrapping div after the monthnav's </div>.
    # Locate the </div> that ends the monthnav and add a second one.
    old_nav_close = '''      <button class="todayBtn" id="today" type="button">Today</button>
    </div>
  </header>'''
    new_nav_close = '''      <button class="todayBtn" id="today" type="button">Today</button>
      </div>
    </div>
  </header>'''
    if old_nav_close not in text:
        sys.exit("Couldn't find monthnav close. Patch manually.")
    text = text.replace(old_nav_close, new_nav_close, 1)

# Add .primary CSS if missing.
if ".primary{" not in text and ".primary {" not in text:
    css_marker = "@media (max-width:620px){"
    if css_marker in text:
        css_add = (
            ".primary{background:var(--green);color:var(--on-accent);border:0;"
            "border-radius:8px;padding:10px 18px;font-family:var(--display);"
            "font-weight:700;font-size:1rem;letter-spacing:.06em;"
            "text-transform:uppercase;cursor:pointer}\n"
            ".primary:hover{filter:brightness(1.07)}\n"
            ".primary[disabled]{opacity:.6;cursor:wait}\n"
        )
        text = text.replace(css_marker, css_add + css_marker, 1)

# -------- Edit 3: insert pull modal HTML before final <script> --------
PULL_MODAL = '''<div id="pullModal" class="modal" hidden>
  <div class="modal-bg" id="pullBg"></div>
  <div class="modal-card" role="dialog" aria-modal="true" aria-labelledby="pullTitle" style="max-width:480px">
    <button class="modal-close" id="pullClose" type="button" aria-label="Close">✕</button>
    <h2 id="pullTitle" class="modal-title">Pull my logbook</h2>
    <p class="modal-sub">Enter your Tension credentials. They never get saved anywhere — the Worker uses them once and discards them.</p>
    <form id="pullForm" autocomplete="off">
      <fieldset style="border:0;padding:0;margin:0;display:flex;flex-direction:column;gap:12px" id="pullFields">
        <label style="display:flex;flex-direction:column;gap:4px">
          <span class="lab" style="font-size:.78rem;letter-spacing:.1em;text-transform:uppercase;color:var(--muted);font-weight:600">Display name</span>
          <input type="text" id="pullName" required maxlength="40" placeholder="Ben Ryan">
        </label>
        <label style="display:flex;flex-direction:column;gap:4px">
          <span class="lab" style="font-size:.78rem;letter-spacing:.1em;text-transform:uppercase;color:var(--muted);font-weight:600">Tension username or email</span>
          <input type="text" id="pullUser" required maxlength="80" autocomplete="username">
        </label>
        <label style="display:flex;flex-direction:column;gap:4px">
          <span class="lab" style="font-size:.78rem;letter-spacing:.1em;text-transform:uppercase;color:var(--muted);font-weight:600">Tension password</span>
          <input type="password" id="pullPass" required maxlength="200" autocomplete="current-password">
        </label>
        <button class="primary" type="submit" id="pullSubmit">Pull logbook</button>
        <p id="pullMsg" role="status" style="margin:0;min-height:1.4em;font-size:.95rem"></p>
      </fieldset>
    </form>
  </div>
</div>

'''
if 'id="pullModal"' not in text:
    # Find the last existing modal (id="modal"), insert new modal after it.
    anchor = '<div id="modal" class="modal"'
    i = text.find(anchor)
    if i < 0:
        sys.exit("Couldn't find existing climber-detail modal.")
    # Find the next <script> tag after the climber modal — insert before it.
    script_idx = text.find("<script>", i)
    if script_idx < 0:
        sys.exit("Couldn't find <script> after existing modal.")
    text = text[:script_idx] + PULL_MODAL + text[script_idx:]

# -------- Pull form JS + wire-up --------
PULL_JS = '''  // ---------- Pull-my-logbook form ----------
  function setupPullForm(){
    var btn = $("#pullBtn");
    if(!WORKER_URL){ btn.hidden = true; return; }
    btn.hidden = false;
    btn.addEventListener("click", openPull);
    $("#pullClose").addEventListener("click", closePull);
    $("#pullBg").addEventListener("click", closePull);
    $("#pullForm").addEventListener("submit", submitPull);
    document.addEventListener("keydown", function(e){
      if(e.key === "Escape" && !$("#pullModal").hidden) closePull();
    });
  }
  function openPull(){
    $("#pullMsg").textContent = "";
    $("#pullMsg").style.color = "";
    $("#pullFields").disabled = false;
    $("#pullSubmit").disabled = false;
    $("#pullSubmit").textContent = "Pull logbook";
    $("#pullModal").hidden = false;
    document.body.style.overflow = "hidden";
    $("#pullName").focus();
  }
  function closePull(){
    $("#pullModal").hidden = true;
    document.body.style.overflow = "";
  }
  async function submitPull(ev){
    ev.preventDefault();
    var msg = $("#pullMsg");
    var name = $("#pullName").value.trim();
    var user = $("#pullUser").value.trim();
    var pass = $("#pullPass").value;
    if(!name || !user || !pass){ msg.textContent = "Fill in every field."; msg.style.color = "var(--pink)"; return; }
    $("#pullFields").disabled = true;
    $("#pullSubmit").textContent = "Pulling…";
    msg.style.color = "var(--muted)";
    msg.textContent = "Signing in to Tension and fetching your logbook. 10-30 seconds.";
    try{
      var res = await fetch(WORKER_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ display_name: name, username: user, password: pass }),
      });
      var data = null;
      try{ data = await res.json(); }catch(e){}
      if(!res.ok){
        msg.style.color = "var(--pink)";
        msg.textContent = (data && data.error) ? data.error : ("Pull failed (HTTP " + res.status + ").");
        $("#pullFields").disabled = false;
        $("#pullSubmit").textContent = "Pull logbook";
        return;
      }
      msg.style.color = "var(--green)";
      msg.textContent = "Pulled " + (data.climbs || 0) + " climbs. Reloading...";
      $("#pullPass").value = "";
      setTimeout(function(){ location.reload(); }, 1500);
    }catch(e){
      msg.style.color = "var(--pink)";
      msg.textContent = "Couldn't reach the pull Worker: " + (e.message || e);
      $("#pullFields").disabled = false;
      $("#pullSubmit").textContent = "Pull logbook";
    }
  }
'''
if "setupPullForm" not in text:
    boot = "setupDrop();\n  setupNav();"
    if boot not in text:
        sys.exit("Couldn't find boot section (setupDrop();). Patch JS manually.")
    text = text.replace(boot, PULL_JS + "\n  " + boot, 1)

# Also call setupPullForm() alongside the other setup functions.
if "setupPullForm();" not in text:
    boot_call = "setupBackups();"
    if boot_call in text:
        text = text.replace(boot_call, boot_call + "\n  setupPullForm();", 1)

if text == orig:
    print("No changes to make — index.html already has the Worker form.")
else:
    path.write_text(text)
    print(f"✓ index.html patched. Worker URL set to {worker_url}")
