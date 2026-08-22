import { motion } from "framer-motion";

const CRISES = [
  { kind: "heatwave", label: "🌡️ Heatwave" },
  { kind: "drought", label: "💧 Drought" },
  { kind: "energy_shortage", label: "⚡ Energy shortage" },
  { kind: "crop_failure", label: "🌾 Crop failure" },
  { kind: "earthquake", label: "🏚️ Earthquake" },
  { kind: "shipping_disruption", label: "🚢 Shipping disruption" },
  { kind: "semiconductor_shortage", label: "🔌 Chip shortage" },
];

export default function ControlStrip({ missions, onSetMission, onInjectCrisis, onRandomCrisis }) {
  return (
    <div id="control-strip">
      <div className="control-group">
        <span className="control-group-label">Mission</span>
        <select id="mission-select" defaultValue="">
          <option value="">— none —</option>
          {Object.entries(missions || {}).map(([key, m]) => (
            <option key={key} value={key} title={m.description}>
              {m.title}
            </option>
          ))}
        </select>
        <button
          onClick={(e) => {
            const select = e.currentTarget.previousSibling;
            if (select.value) onSetMission(select.value);
          }}
        >
          Activate
        </button>
      </div>
      <div className="control-group crisis-buttons">
        <span className="control-group-label">Inject crisis</span>
        {CRISES.map((c) => (
          <motion.button
            key={c.kind}
            whileTap={{ scale: 0.94 }}
            whileHover={{ y: -1 }}
            onClick={() => onInjectCrisis(c.kind)}
          >
            {c.label}
          </motion.button>
        ))}
        <motion.button
          className="random-crisis"
          whileTap={{ scale: 0.94 }}
          whileHover={{ y: -1 }}
          onClick={onRandomCrisis}
        >
          🎲 GENERATE RANDOM CRISIS
        </motion.button>
      </div>
    </div>
  );
}
