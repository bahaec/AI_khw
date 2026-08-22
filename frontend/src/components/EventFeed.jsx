import { useEffect, useRef } from "react";

function classifyEvent(type) {
  if (type === "agent_decision") return "decision";
  if (type === "contract_flow") return "contract_flow";
  if (type === "contract_breach") return "contract_breach";
  if (type === "crisis_injected") return "crisis";
  if (type === "welfare") return "welfare";
  if (type === "build_complete") return "build";
  return "";
}

function summarizeEvent(evt) {
  switch (evt.type) {
    case "agent_decision":
      return `${evt.agent} (${evt.brain_kind}): ${evt.reasoning}`;
    case "contract_flow":
      return `${evt.from} → ${evt.to}: ${evt.quantity} ${evt.resource} delivered`;
    case "contract_breach":
      return `${evt.from} → ${evt.to}: contract BREACHED (${evt.resource})`;
    case "crisis_injected":
      return `${evt.kind} hit ${(evt.targets || []).join(", ")} (severity ${evt.severity})`;
    case "welfare":
      return `global welfare ${evt.global_welfare} — ${evt.note || ""}`;
    case "mission_set":
      return `mission activated: ${evt.title}`;
    case "reset":
      return "simulation reset";
    default:
      return evt.text || JSON.stringify(evt);
  }
}

// This feed receives a very high sustained message rate for the life of the
// page (one contract_flow per active contract, plus decisions/welfare/etc,
// every tick, forever) -- a plain `events.map(...)` keyed list held up fine
// short-term in testing but drifted out of sync with the DOM under long
// sustained high-frequency churn. Rather than let React reconcile this
// specific list every render, the container is rendered once as an empty
// element and its children are managed entirely imperatively in the effect
// below (append new, drop oldest past the cap) -- React never touches its
// contents again, so there's nothing for reconciliation to get wrong.
export default function EventFeed({ events }) {
  const listRef = useRef(null);
  const renderedKeys = useRef(new Set());

  useEffect(() => {
    const el = listRef.current;
    if (!el) return;

    for (const evt of events) {
      if (renderedKeys.current.has(evt._key)) continue;
      renderedKeys.current.add(evt._key);

      const item = document.createElement("div");
      item.className = `event-item ${classifyEvent(evt.type)}`;
      item.dataset.key = String(evt._key);

      const tag = document.createElement("span");
      tag.className = "tag";
      tag.textContent = `[${evt.type}]`;
      item.appendChild(tag);
      item.appendChild(document.createTextNode(evt.text || summarizeEvent(evt)));

      el.appendChild(item);
    }

    while (el.children.length > events.length) {
      const oldest = el.firstChild;
      renderedKeys.current.delete(Number(oldest.dataset.key));
      el.removeChild(oldest);
    }
  }, [events]);

  return (
    <div className="event-feed">
      <h3>Live Event Feed</h3>
      <div className="event-list" ref={listRef} />
    </div>
  );
}
