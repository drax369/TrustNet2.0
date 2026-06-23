import { useState, useEffect, useRef } from "react"
import { useAuth } from "../context/AuthContext"
import axios from "axios"

const API = "http://127.0.0.1:8000"

// ─── Colour map for node types ────────────────────────────────────────────
const NODE_COLOURS = {
  report:   "#6366f1",
  aadhaar:  "#ef4444",
  ip:       "#f59e0b",
  document: "#22c55e",
  pan:      "#8b5cf6",
}

const NODE_LABELS = {
  report:   "📄 Report",
  aadhaar:  "🪪 Aadhaar",
  ip:       "🌐 IP",
  document: "📋 Document",
  pan:      "🔑 PAN",
}

function buildGraphData(reports, fraudMemory) {
  const nodes = []
  const links = []
  const seen  = new Set()

  const addNode = (id, type, label, risk) => {
    if (!seen.has(id)) {
      seen.add(id)
      nodes.push({ id, type, label, risk: risk || 0 })
    }
  }

  // Add report nodes
  reports.forEach(r => {
    addNode(
      r.id, "report",
      `${r.filename.slice(0, 16)}...\n${r.risk_level}`,
      r.combined_risk_score
    )
  })

  // Add fraud memory connections
  fraudMemory.forEach(m => {
    if (m.aadhaar_hash) {
      const aId = `aadhaar_${m.aadhaar_hash.slice(0, 8)}`
      addNode(aId, "aadhaar", `Aadhaar\n${m.aadhaar_hash.slice(0, 8)}`, 80)
      if (m.report_id && seen.has(m.report_id)) {
        links.push({ source: m.report_id, target: aId, type: "aadhaar" })
      }
    }
    if (m.ip_hash) {
      const iId = `ip_${m.ip_hash.slice(0, 8)}`
      addNode(iId, "ip", `IP\n${m.ip_hash.slice(0, 8)}`, 70)
      if (m.report_id && seen.has(m.report_id)) {
        links.push({ source: m.report_id, target: iId, type: "ip" })
      }
    }
    if (m.document_hash) {
      const dId = `doc_${m.document_hash.slice(0, 8)}`
      addNode(dId, "document", `Doc\n${m.document_hash.slice(0, 8)}`, 90)
      if (m.report_id && seen.has(m.report_id)) {
        links.push({ source: m.report_id, target: dId, type: "document_hash" })
      }
    }
    if (m.pan_hash) {
      const pId = `pan_${m.pan_hash.slice(0, 8)}`
      addNode(pId, "pan", `PAN\n${m.pan_hash.slice(0, 8)}`, 85)
      if (m.report_id && seen.has(m.report_id)) {
        links.push({ source: m.report_id, target: pId, type: "pan" })
      }
    }
  })

  return { nodes, links }
}

export default function KnowledgeGraphPage() {
  const { token }               = useAuth()
  const [reports,      setReports]      = useState([])
  const [fraudMemory,  setFraudMemory]  = useState([])
  const [graphData,    setGraphData]    = useState({ nodes: [], links: [] })
  const [selected,     setSelected]     = useState(null)
  const [loading,      setLoading]      = useState(true)
  const headers = { Authorization: `Bearer ${token}` }

  useEffect(() => { loadData() }, [])

  async function loadData() {
    setLoading(true)
    try {
      const [repRes, memRes] = await Promise.all([
        axios.get(`${API}/reports?limit=50`, { headers }),
        axios.get(`${API}/fraud-memory/list`,  { headers }).catch(() => ({ data: { entries: [] } }))
      ])
      const reps = repRes.data.reports || []
      const mem  = memRes.data.entries  || []
      setReports(reps)
      setFraudMemory(mem)
      setGraphData(buildGraphData(reps, mem))
    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
    }
  }

  const RISK_COLOUR = s =>
    s >= 60 ? "#ef4444" : s >= 30 ? "#f59e0b" : "#22c55e"

  return (
    <div style={{ padding: "0 0 40px" }}>

      {/* Header */}
      <div style={{ marginBottom: 24 }}>
        <div style={{
          fontSize: 20, fontWeight: 600,
          color: "#e2e8f0", marginBottom: 4
        }}>
          Fraud Knowledge Graph
        </div>
        <div style={{ fontSize: 13, color: "#64748b" }}>
          Visual network of fraud connections across documents,
          identities, and IP addresses
        </div>
      </div>

      {/* Legend */}
      <div style={{
        display: "flex", gap: 16, marginBottom: 20,
        flexWrap: "wrap"
      }}>
        {Object.entries(NODE_LABELS).map(([type, label]) => (
          <div key={type} style={{
            display: "flex", alignItems: "center", gap: 6,
            fontSize: 12, color: "#94a3b8"
          }}>
            <div style={{
              width: 10, height: 10, borderRadius: "50%",
              background: NODE_COLOURS[type]
            }} />
            {label}
          </div>
        ))}
      </div>

      <div style={{
        display: "grid",
        gridTemplateColumns: selected ? "1fr 300px" : "1fr",
        gap: 16
      }}>

        {/* Graph canvas */}
        <div style={{
          background: "#1a1d27",
          border: "1px solid #2d3148",
          borderRadius: 12,
          minHeight: 500,
          display: "flex",
          alignItems: "center",
          justifyContent: "center",
          position: "relative",
          overflow: "hidden",
          padding: 20
        }}>
          {loading ? (
            <div style={{ color: "#64748b", fontSize: 14 }}>
              Loading graph...
            </div>
          ) : graphData.nodes.length === 0 ? (
            <div style={{
              textAlign: "center", color: "#64748b"
            }}>
              <div style={{ fontSize: 32, marginBottom: 12 }}>🕸️</div>
              <div style={{ fontSize: 14, marginBottom: 8 }}>
                No fraud connections yet
              </div>
              <div style={{ fontSize: 12 }}>
                Confirm fraud cases using the Analysis tab to
                populate the knowledge graph
              </div>
            </div>
          ) : (
            <GraphCanvas
              data={graphData}
              onNodeClick={setSelected}
            />
          )}
        </div>

        {/* Selected node detail */}
        {selected && (
          <div style={{
            background: "#1a1d27",
            border: "1px solid #2d3148",
            borderRadius: 12, padding: 20
          }}>
            <div style={{
              display: "flex", justifyContent: "space-between",
              alignItems: "center", marginBottom: 16
            }}>
              <div style={{
                fontSize: 13, fontWeight: 500, color: "#e2e8f0"
              }}>
                Node Details
              </div>
              <button
                onClick={() => setSelected(null)}
                style={{
                  background: "transparent", border: "none",
                  color: "#64748b", cursor: "pointer", fontSize: 16
                }}
              >×</button>
            </div>

            <div style={{
              display: "inline-block", fontSize: 11,
              padding: "2px 8px", borderRadius: 10,
              background: NODE_COLOURS[selected.type] + "33",
              color: NODE_COLOURS[selected.type],
              marginBottom: 12
            }}>
              {NODE_LABELS[selected.type] || selected.type}
            </div>

            {[
              ["ID",    selected.id],
              ["Type",  selected.type],
              ["Risk",  selected.risk ? `${selected.risk}/100` : "N/A"],
            ].map(([k, v]) => (
              <div key={k} style={{
                display: "flex", justifyContent: "space-between",
                padding: "8px 0",
                borderBottom: "1px solid #1e2235",
                fontSize: 12
              }}>
                <span style={{ color: "#64748b" }}>{k}</span>
                <span style={{
                  color: k === "Risk"
                    ? RISK_COLOUR(selected.risk)
                    : "#94a3b8",
                  fontWeight: k === "Risk" ? 600 : 400,
                  maxWidth: 160,
                  overflow: "hidden",
                  textOverflow: "ellipsis",
                  whiteSpace: "nowrap"
                }}>{v}</span>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Stats */}
      <div style={{
        display: "grid",
        gridTemplateColumns: "repeat(auto-fit, minmax(150px,1fr))",
        gap: 12, marginTop: 16
      }}>
        {[
          { label: "Total nodes",       value: graphData.nodes.length },
          { label: "Connections",        value: graphData.links.length },
          { label: "Report nodes",       value: graphData.nodes.filter(n => n.type === "report").length },
          { label: "Identity nodes",     value: graphData.nodes.filter(n => ["aadhaar","pan"].includes(n.type)).length },
          { label: "Network nodes",      value: graphData.nodes.filter(n => n.type === "ip").length },
        ].map(s => (
          <div key={s.label} style={{
            background: "#1a1d27",
            border: "1px solid #2d3148",
            borderRadius: 10, padding: "12px 16px"
          }}>
            <div style={{
              fontSize: 20, fontWeight: 600,
              color: "#6366f1", marginBottom: 4
            }}>
              {s.value}
            </div>
            <div style={{ fontSize: 11, color: "#64748b" }}>
              {s.label}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

// ─── Canvas-based graph renderer ─────────────────────────────────────────

function GraphCanvas({ data, onNodeClick }) {
  const canvasRef = useRef(null)
  const [positions, setPositions] = useState({})
  const animRef    = useRef(null)
  const posRef     = useRef({})
  const velRef     = useRef({})

  useEffect(() => {
    // Initialise random positions
    const pos = {}
    const vel = {}
    data.nodes.forEach(n => {
      pos[n.id] = {
        x: 200 + Math.random() * 400,
        y: 100 + Math.random() * 300
      }
      vel[n.id] = { x: 0, y: 0 }
    })
    posRef.current = pos
    velRef.current = vel

    // Force-directed layout simulation
    let tick = 0
    function simulate() {
      if (tick++ > 300) return  // stop after convergence

      const p = posRef.current
      const v = velRef.current

      // Repulsion between all nodes
      data.nodes.forEach(n1 => {
        data.nodes.forEach(n2 => {
          if (n1.id === n2.id) return
          const dx = p[n1.id].x - p[n2.id].x
          const dy = p[n1.id].y - p[n2.id].y
          const d  = Math.sqrt(dx*dx + dy*dy) || 1
          const f  = 3000 / (d * d)
          v[n1.id].x += (dx / d) * f
          v[n1.id].y += (dy / d) * f
        })
      })

      // Attraction along edges
      data.links.forEach(l => {
        const s  = typeof l.source === "object" ? l.source.id : l.source
        const t  = typeof l.target === "object" ? l.target.id : l.target
        if (!p[s] || !p[t]) return
        const dx = p[t].x - p[s].x
        const dy = p[t].y - p[s].y
        const d  = Math.sqrt(dx*dx + dy*dy) || 1
        const f  = d * 0.02
        v[s].x += (dx / d) * f
        v[s].y += (dy / d) * f
        v[t].x -= (dx / d) * f
        v[t].y -= (dy / d) * f
      })

      // Update positions with damping
      data.nodes.forEach(n => {
        v[n.id].x *= 0.85
        v[n.id].y *= 0.85
        p[n.id].x  = Math.max(30, Math.min(770, p[n.id].x + v[n.id].x))
        p[n.id].y  = Math.max(30, Math.min(470, p[n.id].y + v[n.id].y))
      })

      setPositions({...p})
      animRef.current = requestAnimationFrame(simulate)
    }

    animRef.current = requestAnimationFrame(simulate)
    return () => cancelAnimationFrame(animRef.current)
  }, [data])

  function handleClick(e) {
    const rect = e.currentTarget.getBoundingClientRect()
    const mx   = e.clientX - rect.left
    const my   = e.clientY - rect.top
    const p    = posRef.current

    for (const node of data.nodes) {
      const nx = p[node.id]?.x || 0
      const ny = p[node.id]?.y || 0
      if (Math.hypot(mx - nx, my - ny) < 16) {
        onNodeClick(node)
        return
      }
    }
    onNodeClick(null)
  }

  const p = positions

  return (
    <svg
      width="100%" height="500"
      style={{ cursor: "pointer" }}
      onClick={handleClick}
    >
      {/* Edges */}
      {data.links.map((l, i) => {
        const s  = typeof l.source === "object" ? l.source.id : l.source
        const t  = typeof l.target === "object" ? l.target.id : l.target
        if (!p[s] || !p[t]) return null
        return (
          <line key={i}
            x1={p[s].x} y1={p[s].y}
            x2={p[t].x} y2={p[t].y}
            stroke="#2d3148" strokeWidth={1.5}
            strokeOpacity={0.8}
          />
        )
      })}

      {/* Nodes */}
      {data.nodes.map(n => {
        const x = p[n.id]?.x || 0
        const y = p[n.id]?.y || 0
        const c = NODE_COLOURS[n.type] || "#6366f1"
        const r = n.type === "report" ? 14 : 10

        return (
          <g key={n.id}>
            <circle
              cx={x} cy={y} r={r}
              fill={c} fillOpacity={0.85}
              stroke={c} strokeWidth={2}
            />
            <text
              x={x} y={y + r + 12}
              textAnchor="middle"
              fontSize="9"
              fill="#94a3b8"
            >
              {n.type === "report"
                ? n.label.split("\n")[0]
                : n.type.toUpperCase()}
            </text>
          </g>
        )
      })}
    </svg>
  )
}