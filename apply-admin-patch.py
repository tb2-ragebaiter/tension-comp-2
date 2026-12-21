#!/usr/bin/env python3
"""Add the admin unlock + delete buttons to index.html.
Usage: python3 apply-admin-patch.py
Run from the repo root (where index.html lives).
"""
import pathlib
import sys

path = pathlib.Path("index.html")
if not path.exists():
    sys.exit("No index.html in this folder. cd into the repo root first.")
text = path.read_text()

if "adminUnlock" in text:
    print("Admin unlock already applied; nothing to change.")
    sys.exit(0)

# Add the admin unlock button + inline functions right before the Export/Import/Clear row.
old_foot = '''    <div class="foot">
      <button class="ghost" id="exportBtn" type="button">Export backup</button>
      <button class="ghost" id="importBtn" type="button">Import backup</button>
      <input type="file" id="importFile" accept=".json" hidden>
      <button class="ghost danger" id="resetBtn" type="button">Clear local</button>
    </div>'''
new_foot = '''    <div class="foot">
      <button class="ghost" id="exportBtn" type="button">Export backup</button>
      <button class="ghost" id="importBtn" type="button">Import backup</button>
      <input type="file" id="importFile" accept=".json" hidden>
      <button class="ghost" id="adminUnlock" type="button">Admin unlock</button>
      <button class="ghost danger" id="resetBtn" type="button">Clear local</button>
    </div>'''
if old_foot not in text:
    sys.exit("Couldn't find the Manage climbers foot block — patch manually.")
text = text.replace(old_foot, new_foot, 1)

# Enable the X button for repo climbers when admin mode is on, and have it call the Worker.
old_x = '''      var x = h("button",{class:"x", type:"button", title:isRepo?"From the repo's data/ folder":"Remove", disabled:isRepo?true:false, onclick:function(){
        delete state.localClimbers[key]; save(); render();
      }},"✕");'''
new_x = '''      var canDelete = isRepo ? isAdmin() : true;
      var x = h("button",{class:"x", type:"button", title:isRepo?(isAdmin()?"Delete from the repo (admin)":"Admin unlock to delete"):"Remove", disabled:canDelete?false:true, onclick:function(){
        if(isRepo){ adminDeleteClimber(c); }
        else { delete state.localClimbers[key]; save(); render(); }
      }},"✕");'''
if old_x not in text:
    sys.exit("Couldn't find the climbers list X button — patch manually.")
text = text.replace(old_x, new_x, 1)

# Add isAdmin / adminUnlock / adminDeleteClimber functions, and wire them up.
# Insert before the closing of the IIFE, right after setupPullForm() definition area.
inject_marker = "setupDrop();\n  setupNav();\n  setupBackups();\n  setupPullForm();"
if inject_marker not in text:
    sys.exit("Couldn't find setup boot section — patch manually.")

admin_js = '''  // ---------- Admin mode ----------
  function isAdmin(){
    try { return !!sessionStorage.getItem("tbcomp-admin"); } catch(e) { return false; }
  }
  function setAdmin(secret){
    try { sessionStorage.setItem("tbcomp-admin", secret); } catch(e) {}
  }
  function clearAdmin(){
    try { sessionStorage.removeItem("tbcomp-admin"); } catch(e) {}
  }
  function setupAdmin(){
    var btn = $("#adminUnlock");
    btn.textContent = isAdmin() ? "Admin lock" : "Admin unlock";
    btn.addEventListener("click", function(){
      if(isAdmin()){ clearAdmin(); btn.textContent = "Admin unlock"; say("Admin mode off.", ""); render(); return; }
      var secret = prompt("Admin password:");
      if(!secret) return;
      setAdmin(secret);
      btn.textContent = "Admin lock";
      say("Admin mode on. ✕ buttons now work on repo climbers.", "ok");
      render();
    });
  }
  function slugify(s){
    return String(s||"").toLowerCase().replace(/[^a-z0-9]+/g,"_").replace(/^_+|_+$/g,"") || "climber";
  }
  async function adminDeleteClimber(c){
    if(!isAdmin()){ say("Admin unlock first.", "err"); return; }
    var sure = confirm("Delete " + c.name + " from the comp? This removes their CSV from the repo.");
    if(!sure) return;
    // Derive slug from the filename if we have it, else from the name.
    var slug = c.file ? c.file.replace(/_sends\\.csv$/i,"") : slugify(c.name);
    var secret;
    try { secret = sessionStorage.getItem("tbcomp-admin"); } catch(e) { secret = ""; }
    say("Deleting " + c.name + "…", "");
    try {
      var res = await fetch(WORKER_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ action: "delete", admin_secret: secret, slug: slug }),
      });
      var data = null; try { data = await res.json(); } catch(e) {}
      if(!res.ok){
        if(res.status === 401){ clearAdmin(); $("#adminUnlock").textContent = "Admin unlock"; }
        say((data && data.error) ? data.error : ("Delete failed (HTTP " + res.status + ")."), "err");
        return;
      }
      say(c.name + " removed. Reloading…", "ok");
      setTimeout(function(){ location.reload(); }, 1200);
    } catch(e){
      say("Couldn't reach the Worker: " + (e.message || e), "err");
    }
  }
'''
text = text.replace(inject_marker, admin_js + "\n  " + inject_marker, 1)

# Add setupAdmin() call alongside the other setup functions.
text = text.replace("setupPullForm();", "setupPullForm();\n  setupAdmin();", 1)

path.write_text(text)
print("✓ Admin unlock + delete added to index.html.")
