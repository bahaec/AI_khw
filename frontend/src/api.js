// Thin REST + WebSocket client. GET /api/world is the single source of
// truth for full state; the WebSocket only tells us *when* something
// changed and drives the live event feed + "thinking" pulses.

async function jsonFetch(url, opts) {
  const res = await fetch(url, opts);
  if (!res.ok) throw new Error(`${url} -> HTTP ${res.status}`);
  const text = await res.text();
  return text ? JSON.parse(text) : null;
}

function postJson(url, body) {
  return jsonFetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body ?? {}),
  });
}

export const api = {
  world: () => jsonFetch("/api/world"),
  agent: (id) => jsonFetch(`/api/agents/${encodeURIComponent(id)}`),
  devinStatus: () => jsonFetch("/api/devin/status"),
  missions: () => jsonFetch("/api/missions"),
  setMission: (mission) => postJson("/api/mission", { mission }),
  injectCrisis: (kind, severity = 0.75) => postJson("/api/crisis", { kind, severity }),
  randomCrisis: (num_targets = 3) => postJson("/api/crisis/random", { num_targets }),
  start: () => postJson("/api/simulation/start"),
  pause: () => postJson("/api/simulation/pause"),
  step: () => postJson("/api/simulation/tick"),
  reset: () => postJson("/api/simulation/reset"),
};

export function connectWebSocket(onMessage) {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  let ws = null;
  let stopped = false;
  let retryTimer = null;

  function connect() {
    ws = new WebSocket(`${proto}://${location.host}/ws`);
    ws.onmessage = (msg) => {
      try {
        onMessage(JSON.parse(msg.data));
      } catch {
        /* ignore malformed frame */
      }
    };
    ws.onclose = () => {
      if (!stopped) retryTimer = setTimeout(connect, 2000);
    };
    ws.onerror = () => ws && ws.close();
  }

  connect();
  return () => {
    stopped = true;
    if (retryTimer) clearTimeout(retryTimer);
    if (ws) ws.close();
  };
}
