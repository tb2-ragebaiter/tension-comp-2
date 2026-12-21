#!/usr/bin/env python3
"""Add a "Change admin password" button to index.html.
Run AFTER apply-admin-patch.py, from the repo root.
Usage: python3 apply-changepw-patch.py
"""
import pathlib, sys

path = pathlib.Path("index.html")
if not path.exists():
    sys.exit("No index.html in this folder. cd into the repo root first.")
text = path.read_text()

if "adminChangePw" in text:
    print("Change-password already applied; nothing to change.")
    sys.exit(0)
if "adminUnlock" not in text:
    sys.exit("Run apply-admin-patch.py first.")

btn = '<button class="ghost" id="adminUnlock" type="button">Admin unlock</button>'
if btn not in text:
    sys.exit("Couldn't find the Admin unlock button - patch manually.")
text = text.replace(btn, btn + '\n      <button class="ghost" id="adminChangePw" type="button">Change admin password</button>', 1)

marker = "  function slugify(s){"
if marker not in text:
    sys.exit("Couldn't find slugify() - patch manually.")
js = '''  function setupChangePw(){
    $("#adminChangePw").addEventListener("click", async function(){
      if(!isAdmin()){ say("Admin unlock first.", "err"); return; }
      var next = prompt("New admin password (8+ characters):");
      if(!next) return;
      if(next.length < 8){ say("New password must be at least 8 characters.", "err"); return; }
      var again = prompt("Type the new password again:");
      if(again !== next){ say("Passwords did not match. Nothing changed.", "err"); return; }
      var secret; try { secret = sessionStorage.getItem("tbcomp-admin"); } catch(e) { secret = ""; }
      say("Changing password\u2026", "");
      try {
        var res = await fetch(WORKER_URL, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ action: "change_password", admin_secret: secret, new_secret: next }),
        });
        var data = null; try { data = await res.json(); } catch(e) {}
        if(!res.ok){
          if(res.status === 401){ clearAdmin(); $("#adminUnlock").textContent = "Admin unlock"; }
          say((data && data.error) ? data.error : ("Change failed (HTTP " + res.status + ")."), "err");
          return;
        }
        setAdmin(next);
        say("Admin password changed.", "ok");
      } catch(e){
        say("Couldn't reach the Worker: " + (e.message || e), "err");
      }
    });
  }
'''
text = text.replace(marker, js + marker, 1)
if "setupAdmin();" not in text:
    sys.exit("Couldn't find setupAdmin() call - patch manually.")
text = text.replace("setupAdmin();", "setupAdmin();\n  setupChangePw();", 1)
path.write_text(text)
print("\u2713 Change admin password button added to index.html.")
