// Tension comp pull proxy — Cloudflare Worker.
//
// POST {username, password, display_name} to this Worker's URL. It signs in
// to Tension Board 2, pulls the climber's logbook, formats it as the same
// BoardLib-style CSV the site expects, and commits the result to
// data/<slug>_sends.csv in the GitHub repo. It also adds the climber to
// data/manifest.json if they are new.
//
// Nothing about the credentials is stored anywhere — they live in memory for
// one request. GitHub writes use the token this Worker was configured with,
// not the climber's identity, so no git credentials cross the wire either.

const TENSION_HOST = "https://tensionboardapp2.com";
const USER_AGENT = "Kilter%20Board/202 CFNetwork/1568.100.1 Darwin/24.0.0";
const SYNC_START = "1970-01-01 00:00:00.000000";
const MAX_SYNC_PAGES = 30;

export default {
  async fetch(request, env) {
    const cors = corsHeaders(env.ALLOWED_ORIGIN || "*");
    if (request.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
    if (request.method !== "POST") return json({ error: "POST only" }, 405, cors);

    let body;
    try { body = await request.json(); }
    catch { return json({ error: "Expected JSON body" }, 400, cors); }

    const username = (body.username || "").trim();
    const password = body.password || "";
    const display_name = (body.display_name || "").trim();
    if (!username || !password || !display_name) {
      return json({ error: "Need username, password, and display_name" }, 400, cors);
    }

    try {
      // 1) Sign in to Tension.
      const session = await auroraLogin(username, password);

      // 2) Pull all ascents.
      const ascents = await auroraSyncAscents(session.token);

      // 3) Resolve climb names + grades from the D1 catalog, then format CSV.
      const csv = await buildCSV(env.CATALOG, ascents);

      // 4) Commit to GitHub.
      const slug = slugify(username);
      const filename = `${slug}_sends.csv`;
      await githubWriteFile(env, `data/${filename}`, csv, `Logbook pull: ${display_name}`);

      // 5) Ensure the climber is in manifest.json.
      const manifestChanged = await ensureManifestEntry(env, display_name, filename);

      return json({
        status: "ok",
        climbs: ascents.length,
        file: `data/${filename}`,
        manifest_updated: manifestChanged,
      }, 200, cors);
    } catch (err) {
      return json({ error: err.message || String(err) }, err.status || 500, cors);
    }
  },
};

// ---------- Aurora (Tension) API ----------

async function auroraLogin(username, password) {
  const res = await fetch(`${TENSION_HOST}/sessions`, {
    method: "POST",
    headers: {
      "Accept": "application/json",
      "Content-Type": "application/json",
      "User-Agent": USER_AGENT,
    },
    body: JSON.stringify({ username, password, tou: "accepted", pp: "accepted", ua: "app" }),
  });
  if (res.status === 422) {
    const e = new Error("Invalid username or password.");
    e.status = 401;
    throw e;
  }
  if (!res.ok) throw new Error(`Tension login failed (HTTP ${res.status}).`);
  const data = await res.json();
  if (!data || !data.session || !data.session.token) throw new Error("Tension login returned no token.");
  return data.session;
}

async function auroraSyncAscents(token) {
  const out = [];
  let syncDate = SYNC_START;
  let complete = false;
  for (let page = 0; page < MAX_SYNC_PAGES && !complete; page++) {
    const form = `ascents=${encodeURIComponent(syncDate)}`;
    const res = await fetch(`${TENSION_HOST}/sync`, {
      method: "POST",
      headers: {
        "Accept": "application/json",
        "Content-Type": "application/x-www-form-urlencoded",
        "User-Agent": USER_AGENT,
        "Cookie": `token=${token}`,
      },
      body: form,
    });
    if (!res.ok) throw new Error(`Tension sync failed (HTTP ${res.status}).`);
    const data = await res.json();
    complete = !!data._complete;
    if (Array.isArray(data.ascents)) {
      for (const a of data.ascents) out.push(a);
    }
    for (const us of (data.user_syncs || [])) {
      if (us.table_name === "ascents" && us.last_synchronized_at) {
        syncDate = us.last_synchronized_at;
      }
    }
  }
  return out;
}

// ---------- CSV ----------

async function buildCSV(catalog, ascents) {
  // Filter to listed, scorable ascents.
  const listed = ascents.filter(a => a.is_listed !== false);
  if (!listed.length) return headerLine();

  // Resolve climb names and grades from the D1 catalog. We batch the lookups
  // by unique climb_uuid + (climb_uuid, angle) so a logbook with 500 sends
  // produces only two queries — subrequest budget stays tiny.
  const climbUuids = Array.from(new Set(listed.map(a => a.climb_uuid)));
  const names = await catalogClimbNames(catalog, climbUuids);

  const anglePairs = Array.from(new Set(listed.map(a => `${a.climb_uuid}|${a.angle}`)));
  const stats = await catalogClimbStats(catalog, anglePairs);

  const grades = await catalogDifficultyGrades(catalog);

  // Shape rows like BoardLib's logbook CSV. The site only reads a subset of
  // these columns; we still emit all of them for compatibility.
  const rows = listed.map(a => {
    const name = names.get(a.climb_uuid) || "";
    const key = `${a.climb_uuid}|${a.angle}`;
    const st = stats.get(key) || {};
    const displayedGrade = gradeOf(grades, st.display_difficulty);
    const loggedGrade = gradeOf(grades, a.difficulty) || displayedGrade;
    const tries = a.attempt_id || a.bid_count || 1;
    return {
      board: "tension",
      angle: a.angle,
      climb_name: name,
      date: (a.climbed_at || "").slice(0, 19),
      logged_grade: loggedGrade,
      displayed_grade: displayedGrade,
      is_benchmark: !!(st.benchmark_difficulty),
      tries: tries,
      is_mirror: !!a.is_mirror,
      sessions_count: "",
      tries_total: "",
      is_repeat: false,
      is_ascent: true,
      comment: (a.comment || "").replace(/[\r\n]+/g, " "),
    };
  });
  // Sort oldest first and compute sessions_count, tries_total, is_repeat
  // per (climb_name, is_mirror, angle) — same shape BoardLib emits.
  rows.sort((x, y) => (x.date + x.climb_name).localeCompare(y.date + y.climb_name));
  const groups = new Map();
  for (const r of rows) {
    const k = `${r.climb_name}|${r.is_mirror ? 1 : 0}|${r.angle}`;
    let g = groups.get(k);
    if (!g) { g = { seenDates: new Set(), triesTotal: 0, first: true }; groups.set(k, g); }
    const day = r.date.slice(0, 10);
    g.seenDates.add(day);
    g.triesTotal += Number(r.tries) || 0;
    r.sessions_count = g.seenDates.size;
    r.tries_total = g.triesTotal;
    r.is_repeat = !g.first;
    g.first = false;
  }

  const header = headerLine();
  const body = rows.map(r => [
    r.board, r.angle, r.climb_name, r.date, r.logged_grade, r.displayed_grade,
    r.is_benchmark ? "True" : "False", r.tries,
    r.is_mirror ? "True" : "False", r.sessions_count, r.tries_total,
    r.is_repeat ? "True" : "False", r.is_ascent ? "True" : "False", r.comment,
  ].map(csvCell).join(",")).join("\n");
  return header + body + "\n";
}

function headerLine() {
  return "board,angle,climb_name,date,logged_grade,displayed_grade,is_benchmark,tries,is_mirror,sessions_count,tries_total,is_repeat,is_ascent,comment\n";
}
function csvCell(v) {
  const s = v == null ? "" : String(v);
  if (/[",\n]/.test(s)) return `"${s.replace(/"/g, '""')}"`;
  return s;
}

// ---------- D1 catalog ----------

async function catalogClimbNames(db, uuids) {
  const m = new Map();
  if (!uuids.length) return m;
  const batches = chunk(uuids, 100);
  for (const batch of batches) {
    const placeholders = batch.map(() => "?").join(",");
    const stmt = db.prepare(`SELECT uuid, name FROM climbs WHERE uuid IN (${placeholders})`).bind(...batch);
    const { results } = await stmt.all();
    for (const r of (results || [])) m.set(r.uuid, r.name);
  }
  return m;
}
async function catalogClimbStats(db, anglePairs) {
  const m = new Map();
  if (!anglePairs.length) return m;
  // Split into separate IN lists of climb_uuid grouped by angle.
  const byAngle = new Map();
  for (const p of anglePairs) {
    const [uuid, angle] = p.split("|");
    if (!byAngle.has(angle)) byAngle.set(angle, []);
    byAngle.get(angle).push(uuid);
  }
  for (const [angle, uuids] of byAngle.entries()) {
    for (const batch of chunk(uuids, 100)) {
      const placeholders = batch.map(() => "?").join(",");
      const stmt = db.prepare(
        `SELECT climb_uuid, angle, display_difficulty, benchmark_difficulty
         FROM climb_stats WHERE angle = ? AND climb_uuid IN (${placeholders})`
      ).bind(Number(angle), ...batch);
      const { results } = await stmt.all();
      for (const r of (results || [])) m.set(`${r.climb_uuid}|${r.angle}`, r);
    }
  }
  return m;
}
async function catalogDifficultyGrades(db) {
  const { results } = await db.prepare(
    "SELECT difficulty, boulder_name FROM difficulty_grades"
  ).all();
  const m = new Map();
  for (const r of (results || [])) m.set(Number(r.difficulty), r.boulder_name);
  return m;
}
function gradeOf(grades, diff) {
  if (diff == null) return "";
  return grades.get(Math.round(diff)) || "";
}
function chunk(a, n) { const o = []; for (let i = 0; i < a.length; i += n) o.push(a.slice(i, i + n)); return o; }

// ---------- GitHub ----------

async function githubWriteFile(env, path, content, message) {
  const existing = await githubGetFile(env, path);
  const encoded = base64encode(new TextEncoder().encode(content));
  const res = await fetch(
    `https://api.github.com/repos/${env.GH_OWNER}/${env.GH_REPO}/contents/${encodeURIComponent(path)}`,
    {
      method: "PUT",
      headers: {
        "Authorization": `Bearer ${env.GH_TOKEN}`,
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "tension-comp-pull-worker",
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        message,
        content: encoded,
        sha: existing ? existing.sha : undefined,
        branch: "main",
      }),
    }
  );
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`GitHub write failed: HTTP ${res.status} ${text.slice(0, 200)}`);
  }
}

async function githubGetFile(env, path) {
  const res = await fetch(
    `https://api.github.com/repos/${env.GH_OWNER}/${env.GH_REPO}/contents/${encodeURIComponent(path)}?ref=main`,
    {
      headers: {
        "Authorization": `Bearer ${env.GH_TOKEN}`,
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "tension-comp-pull-worker",
      },
    }
  );
  if (res.status === 404) return null;
  if (!res.ok) throw new Error(`GitHub read failed: HTTP ${res.status}`);
  return res.json();
}

async function ensureManifestEntry(env, displayName, filename) {
  const existing = await githubGetFile(env, "data/manifest.json");
  let manifest = { climbers: [] };
  if (existing && existing.content) {
    try {
      const text = new TextDecoder().decode(base64decode(existing.content.replace(/\n/g, "")));
      manifest = JSON.parse(text);
      if (!Array.isArray(manifest.climbers)) manifest.climbers = [];
    } catch { /* fall through with empty manifest */ }
  }
  const already = manifest.climbers.some(c => c && (c.file === filename || (c.name || "").toLowerCase() === displayName.toLowerCase()));
  if (already) {
    // Update filename if the name matched but file differs, and update displayed name.
    manifest.climbers = manifest.climbers.map(c =>
      c && (c.name || "").toLowerCase() === displayName.toLowerCase()
        ? { name: displayName, file: filename }
        : c
    );
  } else {
    manifest.climbers.push({ name: displayName, file: filename });
  }
  const serialized = JSON.stringify(manifest, null, 2) + "\n";
  // Only write if content changed, to avoid empty commits.
  const encoded = base64encode(new TextEncoder().encode(serialized));
  if (existing && existing.content && existing.content.replace(/\n/g, "") === encoded) return false;
  await githubWriteFile(env, "data/manifest.json", serialized, `Register climber ${displayName}`);
  return true;
}

// ---------- helpers ----------

function slugify(s) {
  return String(s).toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "") || "climber";
}
function json(body, status = 200, headers = {}) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...headers },
  });
}
function corsHeaders(origin) {
  return {
    "Access-Control-Allow-Origin": origin,
    "Access-Control-Allow-Methods": "POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type",
    "Access-Control-Max-Age": "86400",
  };
}
function base64encode(bytes) {
  let bin = "";
  for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
  return btoa(bin);
}
function base64decode(s) {
  const bin = atob(s);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}
