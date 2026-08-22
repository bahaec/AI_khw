import { useCallback, useEffect, useRef, useState } from "react";
import { api, connectWebSocket } from "./api.js";
import Topbar from "./components/Topbar.jsx";
import ControlStrip from "./components/ControlStrip.jsx";
import WorldMap from "./components/WorldMap.jsx";
import AgentDetail from "./components/AgentDetail.jsx";
import BuilderPanel from "./components/BuilderPanel.jsx";
import EventFeed from "./components/EventFeed.jsx";

const REFRESH_ON = new Set([
  "welfare",
  "crisis_injected",
  "mission_set",
  "reset",
  "contract_flow",
  "contract_breach",
]);

export default function App() {
  const [world, setWorld] = useState(null);
  const [devinStatus, setDevinStatus] = useState(null);
  const [missions, setMissions] = useState({});
  const [selectedAgentId, setSelectedAgentId] = useState(null);
  const [events, setEvents] = useState([]);
  const [running, setRunning] = useState(true);
  const eventKey = useRef(0);

  const refreshWorld = useCallback(async () => {
    const data = await api.world();
    setWorld(data);
  }, []);

  // Appended (not prepended) so React's keyed reconciliation only ever adds
  // a node at the tail / drops one at the head -- newest-first display order
  // is a pure CSS flip (.event-list is column-reverse), see EventFeed.jsx.
  const pushEvent = useCallback((evt) => {
    eventKey.current += 1;
    setEvents((prev) => [...prev, { ...evt, _key: eventKey.current }].slice(-150));
  }, []);

  useEffect(() => {
    refreshWorld();
    api.devinStatus().then(setDevinStatus).catch(() => {});
    api.missions().then(setMissions).catch(() => {});
    const poll = setInterval(() => {
      api.devinStatus().then(setDevinStatus).catch(() => {});
    }, 15000);
    return () => clearInterval(poll);
  }, [refreshWorld]);

  useEffect(() => {
    const disconnect = connectWebSocket((evt) => {
      if (evt.type === "snapshot") return;

      if (evt.type === "tick_start") return; // noise -- every tick, no summary worth showing

      if (evt.type === "thinking_status") {
        const thinkingIds = new Set(evt.agents || []);
        setWorld((prev) => {
          if (!prev) return prev;
          const agents = { ...prev.agents };
          for (const id of Object.keys(agents)) {
            const wasThinking = !!agents[id].thinking;
            const isThinking = thinkingIds.has(id);
            if (wasThinking !== isThinking) agents[id] = { ...agents[id], thinking: isThinking };
          }
          return { ...prev, agents };
        });
        return;
      }

      pushEvent(evt);
      if (REFRESH_ON.has(evt.type)) refreshWorld();
      if (evt.type === "build_complete") api.devinStatus().then(setDevinStatus).catch(() => {});
    });
    return disconnect;
  }, [refreshWorld, pushEvent]);

  const handleShowContract = useCallback(
    (contract) => {
      pushEvent({
        type: "contract_flow",
        text: `Contract #${contract.id}: ${contract.provider} → ${contract.receiver} — ${contract.quantity} ${contract.resource} (${contract.status}). ${contract.rationale || ""}`,
      });
    },
    [pushEvent]
  );

  const handleStart = useCallback(async () => setRunning((await api.start()).running), []);
  const handlePause = useCallback(async () => setRunning((await api.pause()).running), []);
  const handleStep = useCallback(async () => {
    await api.step();
    refreshWorld();
  }, [refreshWorld]);
  const handleReset = useCallback(async () => {
    await api.reset();
    setSelectedAgentId(null);
    await refreshWorld();
  }, [refreshWorld]);

  const handleSetMission = useCallback((mission) => api.setMission(mission), []);
  const handleInjectCrisis = useCallback((kind) => api.injectCrisis(kind), []);
  const handleRandomCrisis = useCallback(() => api.randomCrisis(3), []);

  return (
    <>
      <Topbar
        world={world}
        devinStatus={devinStatus}
        running={running}
        onStart={handleStart}
        onPause={handlePause}
        onStep={handleStep}
        onReset={handleReset}
      />
      <ControlStrip
        missions={missions}
        onSetMission={handleSetMission}
        onInjectCrisis={handleInjectCrisis}
        onRandomCrisis={handleRandomCrisis}
      />
      <main id="layout">
        <section id="map-panel">
          <WorldMap
            world={world}
            selectedAgentId={selectedAgentId}
            onSelectAgent={setSelectedAgentId}
            onShowContract={handleShowContract}
          />
        </section>
        <aside id="side-panel">
          <AgentDetail agentId={selectedAgentId} />
          <BuilderPanel builds={devinStatus?.active_builds} />
          <EventFeed events={events} />
        </aside>
      </main>
    </>
  );
}
