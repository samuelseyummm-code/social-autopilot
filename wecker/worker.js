// Zuverlässiger Wecker: startet die GitHub-Workflows pünktlich (GitHubs eigener Zeitplan ist unzuverlässig).
const REPO = "samuelseyummm-code/social-autopilot";
// Post-Zeiten in deutscher Zeit (wie config.yaml)
const POST_SLOTS = ["08:00", "09:30", "11:00", "12:30", "14:00", "15:30", "17:00", "18:30", "20:00", "21:30"];
const JOBS = { "05:00": "generate.yml", "14:30": "generate.yml", "06:00": "stats.yml" };

function berlinTime(date) {
  const p = new Intl.DateTimeFormat("de-DE", { timeZone: "Europe/Berlin", hour: "2-digit", minute: "2-digit", hourCycle: "h23" })
    .formatToParts(date);
  const h = p.find(x => x.type === "hour").value, m = Number(p.find(x => x.type === "minute").value);
  return `${h}:${m < 30 ? "00" : "30"}`; // auf halbe Stunde abrunden (Cron läuft um :01 und :31)
}

async function dispatch(env, workflow) {
  const r = await fetch(`https://api.github.com/repos/${REPO}/actions/workflows/${workflow}/dispatches`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${env.GH_TOKEN}`,
      Accept: "application/vnd.github+json",
      "User-Agent": "autopilot-wecker",
    },
    body: JSON.stringify({ ref: "main" }),
  });
  console.log(workflow, r.status, r.status === 204 ? "" : await r.text());
  return r.status;
}

export default {
  async scheduled(event, env) {
    const t = berlinTime(new Date(event.scheduledTime));
    const todo = [];
    if (POST_SLOTS.includes(t)) todo.push("post.yml");
    if (JOBS[t]) todo.push(JOBS[t]);
    for (const w of todo) await dispatch(env, w);
  },
  // Testaufruf: https://<worker>/?run=post.yml  (nur mit Schlüssel ?key=...)
  async fetch(req, env) {
    const u = new URL(req.url);
    if (!env.TEST_KEY || u.searchParams.get("key") !== env.TEST_KEY) return new Response("ok");
    const w = u.searchParams.get("run") || "post.yml";
    return new Response(`${w}: ${await dispatch(env, w)}`);
  },
};
