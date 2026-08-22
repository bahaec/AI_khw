import { useEffect, useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { api } from "../api.js";
import { KIND_COLOR, KIND_LABEL } from "../constants.js";
import { flagUrl } from "../flags.js";

function escapeSafe(str) {
  return str ?? "";
}

function ResourceRow({ name, r }) {
  const pct = Math.max(0, Math.min(100, Math.round((r.stock / (r.baseline || r.stock || 1)) * 100)));
  const color = pct >= 90 ? "#3ecf8e" : pct >= 60 ? "#e0a53a" : "#ff5c5c";
  return (
    <div className="res-row">
      <div className="res-label">
        <span>
          {name}
          {r.unit ? ` (${r.unit})` : ""}
        </span>
        <span>
          {r.stock} / {r.baseline}
        </span>
      </div>
      <div className="res-bar-bg">
        <motion.div
          className="res-bar-fill"
          style={{ background: color }}
          initial={{ width: 0 }}
          animate={{ width: `${pct}%` }}
          transition={{ duration: 0.6, ease: "easeOut" }}
        />
      </div>
    </div>
  );
}

export default function AgentDetail({ agentId }) {
  const [agent, setAgent] = useState(null);

  useEffect(() => {
    if (!agentId) return;
    let cancelled = false;
    api.agent(agentId).then((data) => {
      if (!cancelled) setAgent(data);
    });
    return () => {
      cancelled = true;
    };
  }, [agentId]);

  if (!agentId) {
    return (
      <div className="detail-empty">
        Click any agent on the map to inspect its resources, objectives and latest reasoning.
      </div>
    );
  }
  if (!agent || agent.id !== agentId) {
    return <div className="detail-empty">Loading…</div>;
  }

  const flag = flagUrl(agent.iso2, 40);
  const reasoning = (agent.reasoning_log || []).slice().reverse().slice(0, 6);
  const contracts = agent.active_contracts || [];

  return (
    <AnimatePresence mode="wait">
      <motion.div
        key={agent.id}
        className="detail-agent"
        initial={{ opacity: 0, x: 12 }}
        animate={{ opacity: 1, x: 0 }}
        exit={{ opacity: 0, x: -12 }}
        transition={{ duration: 0.25 }}
      >
        <h2>
          {flag && <img src={flag} alt="" className="detail-flag" />}
          {escapeSafe(agent.name)}
        </h2>
        <div className="kind-badge" style={{ background: KIND_COLOR[agent.kind] || "#8b96ab" }}>
          {KIND_LABEL[agent.kind] || agent.kind}
        </div>
        <div className="desc">{escapeSafe(agent.description)}</div>

        {agent.devin_session_url && (
          <div className="devin-link">
            <a href={agent.devin_session_url} target="_blank" rel="noopener noreferrer">
              View live Devin session &#8599;
            </a>
          </div>
        )}

        <h4>Resources</h4>
        {Object.keys(agent.resources || {}).length ? (
          Object.entries(agent.resources).map(([name, r]) => <ResourceRow key={name} name={name} r={r} />)
        ) : (
          <div className="empty-note">No tracked resources.</div>
        )}

        <h4>Objectives</h4>
        <div className="objectives-line">{(agent.objectives || []).join(" · ") || "—"}</div>

        <h4>Recent reasoning</h4>
        {reasoning.length ? (
          reasoning.map((r, i) => (
            <div className="reasoning-quote" key={i}>
              "{escapeSafe(r.reasoning)}"
              <span className={`brain-badge ${r.brain_kind?.startsWith("devin") ? "devin" : ""}`}>
                {r.brain_kind || "n/a"}
              </span>
              <div className="reasoning-meta">
                tick {r.tick} &middot; focus: {r.priority_focus || "n/a"}
              </div>
            </div>
          ))
        ) : (
          <div className="empty-note">No decisions logged yet.</div>
        )}

        <h4>Active contracts</h4>
        {contracts.length ? (
          contracts.map((c) => (
            <div className="contract-mini" key={c.id}>
              {c.provider} &rarr; {c.receiver}: <b>{c.quantity} {c.resource}</b> ({c.status})
            </div>
          ))
        ) : (
          <div className="empty-note">None active.</div>
        )}
      </motion.div>
    </AnimatePresence>
  );
}
