import { useEffect, useMemo, useRef, useState, useCallback } from "react";
import { geoNaturalEarth1, geoPath } from "d3-geo";
import { feature } from "topojson-client";
import { motion } from "framer-motion";
import { KIND_COLOR, KIND_RADIUS, RESOURCE_COLOR } from "../constants.js";
import { flagUrl } from "../flags.js";

const MIN_K = 1;
const MAX_K = 10;
const WORLD_ATLAS_URL = "https://cdn.jsdelivr.net/npm/world-atlas@2/countries-110m.json";

function arcPath(a, b) {
  const dx = b[0] - a[0];
  const dy = b[1] - a[1];
  const dist = Math.sqrt(dx * dx + dy * dy) || 1;
  const mx = (a[0] + b[0]) / 2;
  const my = (a[1] + b[1]) / 2;
  const offset = Math.min(60, dist * 0.18);
  const nx = -dy / dist;
  const ny = dx / dist;
  return `M${a[0]},${a[1]} Q${mx + nx * offset},${my + ny * offset} ${b[0]},${b[1]}`;
}

function clamp(v, lo, hi) {
  return Math.min(hi, Math.max(lo, v));
}

export default function WorldMap({ world, selectedAgentId, onSelectAgent, onShowContract }) {
  const containerRef = useRef(null);
  const svgRef = useRef(null);
  const [size, setSize] = useState({ width: 960, height: 600 });
  const [land, setLand] = useState(null);
  const [view, setView] = useState({ k: 1, x: 0, y: 0 });
  const [animated, setAnimated] = useState(false);
  const dragState = useRef(null);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const ro = new ResizeObserver((entries) => {
      const { width, height } = entries[0].contentRect;
      if (width > 0 && height > 0) setSize({ width, height });
    });
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  useEffect(() => {
    let cancelled = false;
    fetch(WORLD_ATLAS_URL)
      .then((r) => r.json())
      .then((topo) => {
        if (cancelled) return;
        setLand(feature(topo, topo.objects.countries));
      })
      .catch((err) => console.warn("world basemap failed to load (offline?)", err));
    return () => {
      cancelled = true;
    };
  }, []);

  const { projection, path } = useMemo(() => {
    const p = geoNaturalEarth1()
      .scale(size.width / 6.2)
      .translate([size.width / 2, size.height / 1.85]);
    return { projection: p, path: geoPath(p) };
  }, [size.width, size.height]);

  const agentXY = useCallback(
    (agent) => {
      if (agent.lat == null || agent.lon == null) return null;
      return projection([agent.lon, agent.lat]);
    },
    [projection]
  );

  const agents = useMemo(
    () => (world ? Object.values(world.agents).filter((a) => a.lat != null && a.lon != null) : []),
    [world]
  );

  const flows = useMemo(() => {
    if (!world) return [];
    return (world.contracts || [])
      .map((c) => {
        const p = world.agents[c.provider];
        const r = world.agents[c.receiver];
        if (!p || !r) return null;
        const a = agentXY(p);
        const b = agentXY(r);
        if (!a || !b) return null;
        return { ...c, a, b };
      })
      .filter(Boolean);
  }, [world, agentXY]);

  const runAnimated = useCallback((next) => {
    setAnimated(true);
    setView(next);
    window.clearTimeout(runAnimated._t);
    runAnimated._t = window.setTimeout(() => setAnimated(false), 380);
  }, []);

  const zoomAt = useCallback(
    (factor, cx, cy) => {
      setView((v) => {
        const newK = clamp(v.k * factor, MIN_K, MAX_K);
        const contentX = (cx - v.x) / v.k;
        const contentY = (cy - v.y) / v.k;
        return { k: newK, x: cx - contentX * newK, y: cy - contentY * newK };
      });
    },
    []
  );

  const onWheel = useCallback(
    (e) => {
      e.preventDefault();
      setAnimated(false);
      const rect = svgRef.current.getBoundingClientRect();
      const cx = e.clientX - rect.left;
      const cy = e.clientY - rect.top;
      const factor = Math.exp(-e.deltaY * 0.0015);
      zoomAt(factor, cx, cy);
    },
    [zoomAt]
  );

  const onPointerDown = useCallback((e) => {
    dragState.current = { startX: e.clientX, startY: e.clientY, origin: { ...view } };
    e.currentTarget.setPointerCapture(e.pointerId);
  }, [view]);

  const onPointerMove = useCallback((e) => {
    if (!dragState.current) return;
    setAnimated(false);
    const { startX, startY, origin } = dragState.current;
    setView({ ...origin, x: origin.x + (e.clientX - startX), y: origin.y + (e.clientY - startY) });
  }, []);

  const onPointerUp = useCallback(() => {
    dragState.current = null;
  }, []);

  const onDoubleClick = useCallback(
    (e) => {
      const rect = svgRef.current.getBoundingClientRect();
      zoomAt(1.7, e.clientX - rect.left, e.clientY - rect.top);
    },
    [zoomAt]
  );

  const resetView = useCallback(() => runAnimated({ k: 1, x: 0, y: 0 }), [runAnimated]);
  const zoomButton = useCallback(
    (factor) => zoomAt(factor, size.width / 2, size.height / 2),
    [zoomAt, size.width, size.height]
  );

  return (
    <div className="map-shell" ref={containerRef}>
      <svg
        ref={svgRef}
        className="map-svg"
        viewBox={`0 0 ${size.width} ${size.height}`}
        onWheel={onWheel}
        onPointerDown={onPointerDown}
        onPointerMove={onPointerMove}
        onPointerUp={onPointerUp}
        onPointerLeave={onPointerUp}
        onDoubleClick={onDoubleClick}
      >
        <g
          className={animated ? "zoom-layer zoom-layer-animated" : "zoom-layer"}
          transform={`translate(${view.x},${view.y}) scale(${view.k})`}
        >
          <g className="layer-land">
            {land &&
              land.features.map((f, i) => <path key={i} className="land" d={path(f)} />)}
          </g>

          <g className="layer-flows">
            {flows.map((f) => (
              <path
                key={f.id}
                className={`flow-line ${f.status === "active" ? "flow" : f.status === "breached" ? "breach" : ""}`}
                d={arcPath(f.a, f.b)}
                stroke={RESOURCE_COLOR[f.resource] || "#888"}
                strokeWidth={Math.max(1.2, Math.min(5, Math.sqrt(f.quantity || 1) * 0.5)) / view.k}
                fill="none"
                onClick={() => onShowContract(f)}
              >
                <title>{`${f.provider} → ${f.receiver}: ${f.quantity} ${f.resource} (${f.status})\n${f.rationale || ""}`}</title>
              </path>
            ))}
          </g>

          <g className="layer-nodes">
            {agents.map((a) => {
              const xy = agentXY(a);
              if (!xy) return null;
              const r = KIND_RADIUS[a.kind] || 7;
              const color = KIND_COLOR[a.kind] || "#8b96ab";
              const flag = flagUrl(a.iso2, 40);
              const selected = a.id === selectedAgentId;
              return (
                <g key={a.id} transform={`translate(${xy[0]},${xy[1]})`}>
                  <g transform={`scale(${1 / view.k})`}>
                    <g
                      className={`agent-node${a.thinking ? " thinking" : ""}${selected ? " selected" : ""}`}
                      onClick={() => onSelectAgent(a.id)}
                    >
                      <circle className="hit" r={r + 10} fill="#000" fillOpacity={0.001} />
                      {a.thinking && <circle className="ring" r={r + 5} stroke={color} />}
                      {selected && <circle className="select-ring" r={r + 8} stroke={color} />}
                      <circle className="core" r={r} fill={color} fillOpacity={0.92} />
                      {flag && (
                        <g transform={`translate(${r + 5},${-7})`}>
                          <rect x={-1} y={-1} width={22} height={16} rx={2} className="flag-frame" />
                          <image href={flag} x={0} y={0} width={20} height={14} className="flag-img" />
                        </g>
                      )}
                      <text x={flag ? r + 30 : r + 5} y={4}>
                        {a.name}
                      </text>
                    </g>
                  </g>
                </g>
              );
            })}
          </g>
        </g>
      </svg>

      <div className="map-hint">scroll / pinch to zoom &middot; drag to pan &middot; double-click to zoom in</div>

      <div className="map-zoom-controls">
        <button onClick={() => zoomButton(1.4)} title="Zoom in">+</button>
        <button onClick={() => zoomButton(1 / 1.4)} title="Zoom out">&minus;</button>
        <button onClick={resetView} title="Reset view">&#8634;</button>
      </div>

      <MapLegend />
    </div>
  );
}

function MapLegend() {
  const entries = Object.entries(KIND_COLOR).filter(([k]) => k !== "crisis" && k !== "builder");
  return (
    <motion.div
      className="map-legend"
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: 0.2, duration: 0.4 }}
    >
      {entries.map(([kind, color]) => (
        <div className="legend-item" key={kind}>
          <span className="legend-swatch" style={{ background: color }} />
          {kind.replace("_", " ")}
        </div>
      ))}
    </motion.div>
  );
}
