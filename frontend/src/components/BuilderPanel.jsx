import { motion, AnimatePresence } from "framer-motion";

export default function BuilderPanel({ builds }) {
  const entries = Object.entries(builds || {});
  return (
    <div className="builder-panel">
      <h3>&#129302; Devin Infrastructure Builder</h3>
      <div className="builder-list">
        <AnimatePresence initial={false}>
          {entries.length === 0 && (
            <div className="empty-note" key="empty">
              No capability gaps identified yet.
            </div>
          )}
          {entries.map(([cap, rec]) => (
            <motion.div
              className="builder-item"
              key={cap}
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: "auto" }}
              exit={{ opacity: 0, height: 0 }}
              transition={{ duration: 0.3 }}
            >
              <div className="cap">{cap}</div>
              <div className="status">
                [{rec.mode}] {rec.status}
                {rec.url && (
                  <>
                    {" — "}
                    <a href={rec.url} target="_blank" rel="noopener noreferrer">session</a>
                  </>
                )}
                {rec.pull_request_url && (
                  <>
                    {" — "}
                    <a href={rec.pull_request_url} target="_blank" rel="noopener noreferrer">PR</a>
                  </>
                )}
              </div>
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
    </div>
  );
}
