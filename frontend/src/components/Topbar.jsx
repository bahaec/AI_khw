import { useEffect, useRef, useState } from "react";
import { motion } from "framer-motion";

function welfareColor(score) {
  if (score == null) return "#8b96ab";
  if (score >= 70) return "#3ecf8e";
  if (score >= 45) return "#e0a53a";
  return "#ff5c5c";
}

function AnimatedScore({ score }) {
  const [pulse, setPulse] = useState(false);
  const prev = useRef(score);
  useEffect(() => {
    if (prev.current !== score) {
      prev.current = score;
      setPulse(true);
      const t = setTimeout(() => setPulse(false), 500);
      return () => clearTimeout(t);
    }
  }, [score]);
  return (
    <motion.div
      className="welfare-score"
      style={{ color: welfareColor(score) }}
      animate={pulse ? { scale: [1, 1.18, 1] } : { scale: 1 }}
      transition={{ duration: 0.5, ease: "easeOut" }}
    >
      {score ?? "--"}
    </motion.div>
  );
}

export default function Topbar({ world, devinStatus, running, onStart, onPause, onStep, onReset }) {
  const welfare = world?.welfare || {};
  const identity = devinStatus?.identity;

  return (
    <header id="topbar">
      <div className="brand">
        <motion.span
          className="brand-globe"
          animate={{ rotate: 360 }}
          transition={{ duration: 40, repeat: Infinity, ease: "linear" }}
        >
          &#127760;
        </motion.span>
        <div>
          <h1>CIVILIZATION OS</h1>
          <div className="subtitle">
            An AI coordination layer for problems no government can solve alone — composed entirely of agents
          </div>
        </div>
      </div>

      <div className="welfare-block">
        <div className="welfare-label">GLOBAL WELFARE</div>
        <AnimatedScore score={welfare.global_welfare} />
        <div className="welfare-breakdown">{welfare.note || ""}</div>
      </div>

      <div className="status-block">
        <div className="devin-status" title={identity ? `Connected as ${identity.user_name || identity.principal_type} · org ${identity.org_id}` : ""}>
          <span className={`dot ${devinStatus ? (devinStatus.live ? "live" : "mock") : ""}`} />
          <span>
            {!devinStatus
              ? "checking Devin…"
              : devinStatus.live
              ? `LIVE — ${identity ? `connected as ${identity.user_name || identity.principal_type}` : "Devin backing: " + (devinStatus.backed_levels.join(", ") || "none")}`
              : "MOCK MODE — no DEVIN_API_KEY configured"}
          </span>
        </div>
        <div className="sim-controls">
          <span id="tick-counter">tick {world?.tick ?? 0}</span>
          <button onClick={onStart} title="Resume" className={running ? "active" : ""}>&#9654;</button>
          <button onClick={onPause} title="Pause">&#10074;&#10074;</button>
          <button onClick={onStep} title="Step one tick">&#8677;</button>
          <button onClick={onReset} title="Reset simulation">&#8635;</button>
        </div>
      </div>
    </header>
  );
}
