import { useState, useEffect } from "react"
import { motion, AnimatePresence, useMotionValue, useSpring, useTransform } from "framer-motion"
import { useAuth } from "../context/AuthContext"

const STATUS_COLOUR = {
  healthy:   { bg: "#0f2318", border: "#14532d", text: "#22c55e", dot: "#22c55e" },
  degraded:  { bg: "#2d1f0e", border: "#78350f", text: "#f59e0b", dot: "#f59e0b" },
  unhealthy: { bg: "#2d1515", border: "#7f1d1d", text: "#ef4444", dot: "#ef4444" },
  unknown:   { bg: "#1a1d27", border: "#2d3148", text: "#64748b", dot: "#64748b" },
  unavailable: { bg: "#1a1d27", border: "#2d3148", text: "#64748b", dot: "#64748b" },
}

const COMPONENT_LABELS = {
  database:       "PostgreSQL Database",
  redis:          "Redis Session Store",
  nlp_model:      "BERT NLP Model",
  cnn_model:      "CNN Forgery Detector",
  face_model:     "InsightFace Verification",
  xgboost_model:  "XGBoost Risk Engine",
  ai_investigator:"Llama 3.2 AI Investigator",
}

// ─── Animated count-up number ──────────────────────────────────────────
function CountUp({ value, suffix = "" }) {
  const motionVal = useMotionValue(0)
  const spring     = useSpring(motionVal, { duration: 800, bounce: 0.15 })
  const display    = useTransform(spring, v => Math.round(v))

  useEffect(() => {
    const numeric = typeof value === "number" ? value : parseFloat(value)
    if (!isNaN(numeric)) motionVal.set(numeric)
  }, [value])

  const isNumeric = typeof value === "number" || !isNaN(parseFloat(value))
  if (!isNumeric) return <>{value}</>

  return <motion.span>{display}</motion.span>
}

function StatusDot({ status }) {
  const c = STATUS_COLOUR[status] || STATUS_COLOUR.unknown
  return (
    <motion.span
      animate={status === "healthy" ? {
        boxShadow: [
          `0 0 4px ${c.dot}`,
          `0 0 10px ${c.dot}`,
          `0 0 4px ${c.dot}`,
        ]
      } : {}}
      transition={{ duration: 2, repeat: Infinity, ease: "easeInOut" }}
      style={{
        display: "inline-block", width: 8, height: 8,
        borderRadius: "50%", background: c.dot,
        marginRight: 8, flexShrink: 0
      }}
    />
  )
}

function ComponentCard({ name, data, delay }) {
  const label  = COMPONENT_LABELS[name] || name
  const status = data?.status || "unknown"
  const c      = STATUS_COLOUR[status] || STATUS_COLOUR.unknown

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, delay, ease: "easeOut" }}
      whileHover={{ y: -2, boxShadow: "0 6px 16px rgba(0,0,0,0.2)" }}
      style={{
        background: c.bg, border: `1px solid ${c.border}`,
        borderRadius: 10, padding: "14px 16px",
        display: "flex", alignItems: "center",
        justifyContent: "space-between"
      }}
    >
      <div style={{ display: "flex", alignItems: "center" }}>
        <StatusDot status={status} />
        <div>
          <div style={{
            fontSize: 13, fontWeight: 500,
            color: "var(--color-text-primary)"
          }}>
            {label}
          </div>
          <div style={{ fontSize: 11, color: "var(--color-text-tertiary)", marginTop: 2 }}>
            {data?.detail || "No detail available"}
          </div>
        </div>
      </div>
      <span style={{
        fontSize: 10, fontWeight: 600,
        color: c.text, textTransform: "uppercase",
        letterSpacing: "0.06em"
      }}>
        {status}
      </span>
    </motion.div>
  )
}

function StatCard({ label, value, colour, delay = 0 }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, delay, ease: "easeOut" }}
      whileHover={{ y: -2, boxShadow: "0 6px 16px rgba(0,0,0,0.2)" }}
      style={{
        background: "var(--color-background-secondary)",
        border: "0.5px solid var(--color-border-tertiary)",
        borderRadius: 10, padding: "16px",
        textAlign: "center"
      }}
    >
      <div style={{
        fontSize: 28, fontWeight: 700,
        color: colour || "var(--color-text-primary)",
        marginBottom: 6
      }}>
        <CountUp value={value} />
      </div>
      <div style={{ fontSize: 11, color: "var(--color-text-tertiary)" }}>
        {label}
      </div>
    </motion.div>
  )
}

function WebhookLog({ token }) {
  const [webhooks, setWebhooks] = useState([])
  const [loading,  setLoading]  = useState(true)

  useEffect(() => {
    fetch("http://localhost:8000/monitoring/webhooks", {
      headers: { Authorization: `Bearer ${token}` }
    })
      .then(r => r.json())
      .then(d => { setWebhooks(d.webhooks || []); setLoading(false) })
      .catch(() => setLoading(false))
  }, [])

  return (
    <div style={{ marginTop: 24 }}>
      <div style={{
        fontSize: 11, fontWeight: 500,
        color: "var(--color-text-tertiary)",
        textTransform: "uppercase",
        letterSpacing: "0.07em", marginBottom: 10
      }}>
        CBS Webhook Log — {webhooks.length} alert(s) fired
      </div>

      {loading && (
        <motion.div
          animate={{ opacity: [0.4, 1, 0.4] }}
          transition={{ duration: 1.4, repeat: Infinity }}
          style={{ fontSize: 12, color: "var(--color-text-tertiary)" }}
        >
          Loading...
        </motion.div>
      )}

      {!loading && webhooks.length === 0 && (
        <motion.div
          initial={{ opacity: 0 }} animate={{ opacity: 1 }}
          style={{
            background: "var(--color-background-secondary)",
            border: "0.5px solid var(--color-border-tertiary)",
            borderRadius: 10, padding: "16px",
            fontSize: 12, color: "var(--color-text-tertiary)",
            textAlign: "center"
          }}
        >
          No webhooks fired yet — upload a HIGH RISK document to trigger one
        </motion.div>
      )}

      <motion.div initial="hidden" animate="visible" variants={{ visible: { transition: { staggerChildren: 0.07 } } }}>
        {webhooks.map((w, i) => (
          <motion.div
            key={i}
            variants={{ hidden: { opacity: 0, x: -10 }, visible: { opacity: 1, x: 0 } }}
            whileHover={{ y: -2, boxShadow: "0 6px 16px rgba(0,0,0,0.2)" }}
            style={{
              background: "#0f2318",
              border: "1px solid #14532d",
              borderRadius: 10, padding: "14px 16px",
              marginBottom: 8
            }}
          >
            <div style={{
              display: "flex", justifyContent: "space-between",
              alignItems: "center", marginBottom: 8
            }}>
              <div style={{
                fontSize: 13, fontWeight: 500,
                color: "#22c55e"
              }}>
                🔔 {w.event_id} — {w.bank}
              </div>
              <motion.span
                initial={{ scale: 0 }}
                animate={{ scale: 1 }}
                transition={{ type: "spring", stiffness: 400, damping: 15, delay: 0.1 }}
                style={{
                  fontSize: 10, background: "#14532d",
                  color: "#22c55e", padding: "2px 8px",
                  borderRadius: 8, fontWeight: 600
                }}
              >
                {w.status}
              </motion.span>
            </div>
            <div style={{
              fontSize: 11, color: "var(--color-text-tertiary)",
              lineHeight: 1.7
            }}>
              <div>📄 File: {w.payload?.alert?.filename}</div>
              <div>🎯 Risk Score: {w.risk_score}/100</div>
              <div>⚡ Action: {w.payload?.alert?.action_required}</div>
              <div>🕐 Fired: {w.fired_at?.replace("T", " ").slice(0, 19)}</div>
              <div style={{ marginTop: 6, fontSize: 10, color: "#64748b" }}>
                Target: {w.payload?.target_system} —
                Signature: {w.delivery?.signature}
              </div>
            </div>
          </motion.div>
        ))}
      </motion.div>
    </div>
  )
}

export default function MonitoringPage() {
  const { token }          = useAuth()
  const [health, setHealth] = useState(null)
  const [loading, setLoading] = useState(true)
  const [lastRefresh, setLastRefresh] = useState(null)
  const [autoRefresh, setAutoRefresh] = useState(false)

  const fetchHealth = async () => {
    setLoading(true)
    try {
      const res  = await fetch("http://localhost:8000/monitoring/health", {
        headers: { Authorization: `Bearer ${token}` }
      })
      const data = await res.json()
      setHealth(data)
      setLastRefresh(new Date().toLocaleTimeString())
    } catch (e) {
      console.error("Health check failed:", e)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { fetchHealth() }, [])

  useEffect(() => {
    if (!autoRefresh) return
    const interval = setInterval(fetchHealth, 15000)
    return () => clearInterval(interval)
  }, [autoRefresh])

  const overall  = health?.overall_status || "unknown"
  const oc       = STATUS_COLOUR[overall] || STATUS_COLOUR.unknown
  const stats    = health?.system_stats || {}
  const components = health?.components || {}

  return (
    <div style={{ padding: "0 0 2rem" }}>

      {/* Header */}
      <motion.div
        initial={{ opacity: 0, y: -6 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3 }}
        style={{
          display: "flex", justifyContent: "space-between",
          alignItems: "flex-start", marginBottom: 24
        }}
      >
        <div>
          <h2 style={{
            fontSize: 20, fontWeight: 600,
            color: "var(--color-text-primary)", margin: "0 0 4px"
          }}>
            System Monitoring
          </h2>
          <p style={{
            fontSize: 12, color: "var(--color-text-tertiary)", margin: 0
          }}>
            Real-time health of all TrustNet components
            {lastRefresh && ` — last checked ${lastRefresh}`}
          </p>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          <motion.button
            onClick={() => setAutoRefresh(a => !a)}
            whileHover={{ scale: 1.03 }}
            whileTap={{ scale: 0.97 }}
            style={{
              fontSize: 12, padding: "6px 12px",
              background: autoRefresh ? "#14532d" : "transparent",
              color: autoRefresh ? "#22c55e" : "var(--color-text-secondary)",
              border: `1px solid ${autoRefresh ? "#14532d" : "var(--color-border-secondary)"}`,
              borderRadius: 8, cursor: "pointer"
            }}
          >
            {autoRefresh ? "⏸ Auto-refresh ON" : "▶ Auto-refresh"}
          </motion.button>
          <motion.button
            onClick={fetchHealth}
            disabled={loading}
            whileHover={!loading ? { scale: 1.03 } : {}}
            whileTap={!loading ? { scale: 0.97 } : {}}
            style={{
              fontSize: 12, padding: "6px 12px",
              background: "var(--color-text-primary)",
              color: "var(--color-background-primary)",
              border: "none", borderRadius: 8, cursor: "pointer",
              display: "inline-flex", alignItems: "center", gap: 6
            }}
          >
            <motion.span
              animate={loading ? { rotate: 360 } : { rotate: 0 }}
              transition={loading ? { duration: 0.7, repeat: Infinity, ease: "linear" } : {}}
              style={{ display: "inline-block" }}
            >
              ↻
            </motion.span>
            {loading ? "Checking..." : "Refresh"}
          </motion.button>
        </div>
      </motion.div>

      {/* Overall status banner */}
      <motion.div
        key={overall}
        initial={{ opacity: 0, scale: 0.97 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 0.3 }}
        style={{
          background: oc.bg, border: `1px solid ${oc.border}`,
          borderRadius: 12, padding: "16px 20px",
          display: "flex", alignItems: "center",
          gap: 12, marginBottom: 20
        }}
      >
        <motion.div
          animate={overall === "healthy" ? {
            boxShadow: [
              `0 0 6px ${oc.dot}`,
              `0 0 14px ${oc.dot}`,
              `0 0 6px ${oc.dot}`,
            ]
          } : {}}
          transition={{ duration: 2, repeat: Infinity, ease: "easeInOut" }}
          style={{
            width: 12, height: 12, borderRadius: "50%",
            background: oc.dot
          }}
        />
        <div>
          <div style={{
            fontSize: 14, fontWeight: 600, color: oc.text,
            textTransform: "capitalize"
          }}>
            System {overall}
          </div>
          <div style={{ fontSize: 11, color: "var(--color-text-tertiary)" }}>
            {health?.version || "TrustNet"} —
            {Object.values(components).filter(c => c.status === "healthy").length}
            /{Object.keys(components).length} components healthy
          </div>
        </div>
      </motion.div>

      {/* Stats grid */}
      <div style={{
        display: "grid",
        gridTemplateColumns: "repeat(auto-fit, minmax(120px, 1fr))",
        gap: 10, marginBottom: 20
      }}>
        <StatCard label="Total Analyses"   value={stats.total_analyses || 0} delay={0} />
        <StatCard label="Confirmed Fraud"  value={stats.confirmed_fraud || 0}
                  colour="#ef4444" delay={0.04} />
        <StatCard label="Analyses Today"   value={stats.analyses_today || 0}
                  colour="#6366f1" delay={0.08} />
        <StatCard label="Detection Layers" value={stats.detection_layers || 7}
                  colour="#22c55e" delay={0.12} />
        <StatCard label="Avg Response"
                  value={`${stats.avg_response_ms || 0}ms`} delay={0.16} />
        <StatCard label="Uptime"           value={stats.uptime || "100%"}
                  colour="#22c55e" delay={0.2} />
      </div>

      {/* Component health grid */}
      <div style={{
        fontSize: 11, fontWeight: 500,
        color: "var(--color-text-tertiary)",
        textTransform: "uppercase",
        letterSpacing: "0.07em",
        marginBottom: 10
      }}>
        Component Health
      </div>
      <div style={{
        display: "grid",
        gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))",
        gap: 8
      }}>
        {Object.entries(components).map(([name, data], i) => (
          <ComponentCard key={name} name={name} data={data} delay={i * 0.05} />
        ))}
      </div>

      {/* CBS Webhook log */}
      <WebhookLog token={token} />

      {/* Version info */}
      {health && (
        <motion.div
          initial={{ opacity: 0 }} animate={{ opacity: 1 }}
          transition={{ delay: 0.3 }}
          style={{
            marginTop: 20, fontSize: 11,
            color: "var(--color-text-tertiary)",
            textAlign: "center"
          }}
        >
          {health.version} — checked at {health.checked_at?.replace("T", " ").slice(0, 19)}
        </motion.div>
      )}
    </div>
  )
}