# index.html patch for the Pull-my-logbook form

Three small edits to the current `index.html`. Each shows what to find
and what to add / change.

---

## 1. Top of the inline `<script>` — add the Worker URL constant

Find the line (near the top of the script, right after the opening `(function(){`):

```js
  var COMP_START = "2027-01"; // When the comp year begins.
```

Add directly **below** it:

```js
  // Cloudflare Worker that pulls logbooks. Deploy worker/ (see worker/README.md),
  // then paste the Worker URL here. Leave as "" to hide the Pull button.
  var WORKER_URL = "";
```

---

## 2. Header — add a "Pull my logbook" button next to the month nav

Find the header block that looks like this:

```html
  <header class="top">
    <div>
      <p class="eyebrow">Tension Board 2 · <span id="seasonLabel">2027 season</span></p>
      <h1>Board Comp</h1>
    </div>
    <div class="monthnav">
      ...
    </div>
  </header>
```

Replace it with:

```html
  <header class="top">
    <div>
      <p class="eyebrow">Tension Board 2 · <span id="seasonLabel">2027 season</span></p>
      <h1>Board Comp</h1>
    </div>
    <div style="display:flex;gap:12px;align-items:flex-end;flex-wrap:wrap">
      <button class="primary" id="pullBtn" type="button" hidden>Pull my logbook</button>
      <div class="monthnav">
        <button class="icon" id="prev" type="button" aria-label="Previous month">&lsaquo;</button>
        <div>
          <div class="lbl" id="mlabel"></div>
          <div class="live" id="liveFlag" hidden>Live · this month</div>
        </div>
        <button class="icon" id="next" type="button" aria-label="Next month">&rsaquo;</button>
        <button class="todayBtn" id="today" type="button">Today</button>
      </div>
    </div>
  </header>
```

(If you already have `.primary` styling you're reusing from the original comp
form, nothing to add. If not, add it to the CSS block near `.ghost`:)

```css
.primary{background:var(--green);color:var(--on-accent);border:0;border-radius:8px;padding:10px 18px;font-family:var(--display);font-weight:700;font-size:1rem;letter-spacing:.06em;text-transform:uppercase;cursor:pointer}
.primary:hover{filter:brightness(1.07)}
.primary[disabled]{opacity:.6;cursor:wait}
```

---

## 3. Before the closing `</body>` — add the pull modal and its handler

Find the existing climber-detail modal:

```html
<div id="modal" class="modal" hidden>
  <div class="modal-bg" id="modalBg"></div>
  ...
</div>
```

Directly **after** that modal (before the `<script>` that boots the page),
add:

```html
<div id="pullModal" class="modal" hidden>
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
```

Then find the existing JS boot block at the bottom of the inline `<script>`:

```js
  setupDrop();
  setupNav();
  setupBackups();
  renderRules();
  render();
  loadManifest();

  // Modal wiring
  $("#modalClose").addEventListener("click", closeClimberDetail);
  $("#modalBg").addEventListener("click", closeClimberDetail);
  document.addEventListener("keydown", function(e){
    if(e.key === "Escape" && !$("#modal").hidden) closeClimberDetail();
  });
})();
```

Add this **inside** the IIFE, right before `setupDrop();` (so it sets up the
pull form alongside everything else):

```js
  // ---------- Pull-my-logbook form ----------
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
    msg.textContent = "Signing in to Tension and fetching your logbook. 10–30 seconds.";
    try{
      var res = await fetch(WORKER_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ display_name: name, username: user, password: pass }),
      });
      var data = null;
      try{ data = await res.json(); }catch(e){ /* non-JSON */ }
      if(!res.ok){
        msg.style.color = "var(--pink)";
        msg.textContent = (data && data.error) ? data.error : ("Pull failed (HTTP " + res.status + ").");
        $("#pullFields").disabled = false;
        $("#pullSubmit").textContent = "Pull logbook";
        return;
      }
      msg.style.color = "var(--green)";
      msg.textContent = "Pulled " + (data.climbs || 0) + " climbs. Reloading…";
      // Clear the password field before reload for hygiene.
      $("#pullPass").value = "";
      setTimeout(function(){ location.reload(); }, 1500);
    }catch(e){
      msg.style.color = "var(--pink)";
      msg.textContent = "Couldn't reach the pull Worker: " + (e.message || e);
      $("#pullFields").disabled = false;
      $("#pullSubmit").textContent = "Pull logbook";
    }
  }
```

And add `setupPullForm();` to the boot section alongside the other `setup*` calls:

```js
  setupDrop();
  setupNav();
  setupBackups();
  setupPullForm();    // <-- new
  renderRules();
  render();
  loadManifest();
```

That's all three changes. Save `index.html`, deploy the Worker, paste the
Worker URL into the `WORKER_URL` constant, commit, push.
