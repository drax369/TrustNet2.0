import { useState } from "react"
import { motion, AnimatePresence } from "framer-motion"
import { AuthProvider, useAuth } from "./context/AuthContext"
import LoginPage from "./pages/LoginPage"
import UploadZone from "./components/UploadZone"
import ReportCard from "./components/ReportCard"
import LayerBreakdown from "./components/LayerBreakdown"
import NetworkPanel from "./components/NetworkPanel"
import MetricsPage from "./pages/MetricsPage"
import axios from "axios"
import KnowledgeGraphPage from "./pages/KnowledgeGraphPage"
import InvestigationPanel from "./components/InvestigationPanel"
import MonitoringPage from "./pages/MonitoringPage"
import UploaderPage from "./pages/UploaderPage"
import SubmissionsPage from "./pages/SubmissionsPage"

const API = "http://127.0.0.1:8000"

const NAV_TABS = [
  { key: "document",    label: "📄 Analysis" },
  { key: "metrics",     label: "📊 Metrics" },
  { key: "monitoring",  label: "🖥 Monitoring" },
  { key: "graph",       label: "🕸️ Fraud Graph" },
  { key: "submissions", label: "📥 Submissions" },
]

function Dashboard() {
  const { user, token, logout }   = useAuth()
  const [docFile,   setDocFile]   = useState(null)
  const [loading,   setLoading]   = useState(false)
  const [report,    setReport]    = useState(null)
  const [netReport, setNetReport] = useState(null)
  const [error,     setError]     = useState(null)
  const [activeTab, setActiveTab] = useState("document")

  const headers = { Authorization: `Bearer ${token}` }

  async function handleAnalyze() {
    if (!docFile) return
    setLoading(true)
    setError(null)
    setReport(null)
    setNetReport(null)

    try {
      const form = new FormData()
      form.append("file", docFile)

      const [docRes, netRes] = await Promise.all([
        axios.post(`${API}/analyze`,         form, { headers }),
        axios.post(`${API}/network/analyze`, form, { headers })
      ])
      setReport(docRes.data)
      setNetReport(netRes.data)
      setActiveTab("document")
    } catch (e) {
      setError(
        e.response?.data?.detail ||
        "Analysis failed. Make sure the backend is running."
      )
    } finally {
      setLoading(false)
    }
  }

  const ROLE_LABEL = {
    bank_officer:  "Bank Officer",
    fraud_analyst: "Fraud Analyst",
    auditor:       "Auditor",
    system_admin:  "System Admin"
  }

  const ROLE_COLOUR = {
    bank_officer:  "#6366f1",
    fraud_analyst: "#f59e0b",
    auditor:       "#22c55e",
    system_admin:  "#ef4444"
  }

  const mainTabActive = ["document", "network"].includes(activeTab)
    ? "document"
    : activeTab

  return (
    <div style={{ minHeight: "100vh", background: "#0f1117" }}>

      {/* Header */}
      <motion.div
        initial={{ opacity: 0, y: -10 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.35, ease: "easeOut" }}
        style={{
          background: "#1a1d27",
          borderBottom: "1px solid #2d3148",
          padding: "14px 32px",
          display: "flex", alignItems: "center", gap: 12
        }}
      >
        <motion.div
          whileHover={{ scale: 1.06, rotate: 3 }}
          style={{
            width: 34, height: 34,
            background: "linear-gradient(135deg, #6366f1, #8b5cf6)",
            borderRadius: 8, display: "flex",
            alignItems: "center", justifyContent: "center",
            fontSize: 16, cursor: "default"
          }}
        >🛡️</motion.div>
        <div>
          <div style={{ fontSize: 16, fontWeight: 600, color: "#fff" }}>
            TrustNet
          </div>
          <div style={{ fontSize: 11, color: "#64748b" }}>
            AI-Powered Fraud Detection
          </div>
        </div>

        {/* Nav tabs with animated sliding pill */}
        <div style={{
          display: "flex", gap: 2, marginLeft: 32,
          position: "relative", background: "#141621",
          borderRadius: 10, padding: 3
        }}>
          {NAV_TABS.map(t => {
            const isActive = mainTabActive === t.key
            return (
              <motion.button
                key={t.key}
                onClick={() => setActiveTab(t.key)}
                whileHover={!isActive ? { color: "#cbd5e1" } : {}}
                whileTap={{ scale: 0.96 }}
                style={{
                  position: "relative", padding: "6px 14px",
                  borderRadius: 8, border: "none",
                  cursor: "pointer", fontSize: 12, fontWeight: 500,
                  background: "transparent",
                  color: isActive ? "#fff" : "#94a3b8",
                  zIndex: 1
                }}
              >
                {isActive && (
                  <motion.div
                    layoutId="nav-pill"
                    transition={{ type: "spring", stiffness: 400, damping: 32 }}
                    style={{
                      position: "absolute", inset: 0,
                      background: "#6366f1", borderRadius: 8,
                      zIndex: -1
                    }}
                  />
                )}
                {t.label}
              </motion.button>
            )
          })}
        </div>

        {/* User info */}
        <div style={{
          marginLeft: "auto", display: "flex",
          alignItems: "center", gap: 16
        }}>
          <div style={{ textAlign: "right" }}>
            <div style={{
              fontSize: 13, fontWeight: 500, color: "#e2e8f0"
            }}>
              {user?.full_name}
            </div>
            <div style={{
              display: "flex", alignItems: "center",
              gap: 5, justifyContent: "flex-end"
            }}>
              <motion.div
                animate={{ opacity: [1, 0.4, 1] }}
                transition={{ duration: 2, repeat: Infinity, ease: "easeInOut" }}
                style={{
                  width: 6, height: 6, borderRadius: "50%",
                  background: ROLE_COLOUR[user?.role]
                }}
              />
              <span style={{ fontSize: 11, color: "#64748b" }}>
                {ROLE_LABEL[user?.role]} • {user?.branch}
              </span>
            </div>
          </div>
          <motion.button
            onClick={logout}
            whileHover={{ scale: 1.03, borderColor: "#475569" }}
            whileTap={{ scale: 0.97 }}
            style={{
              padding: "6px 14px", background: "transparent",
              border: "1px solid #2d3148", borderRadius: 8,
              color: "#94a3b8", fontSize: 12, cursor: "pointer"
            }}
          >
            Sign out
          </motion.button>
        </div>
      </motion.div>

      <div style={{ maxWidth: 1100, margin: "0 auto", padding: "32px 24px" }}>

        <AnimatePresence mode="wait">
          {activeTab === "metrics" && (
            <motion.div key="metrics" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.2 }}>
              <MetricsPage />
            </motion.div>
          )}
          {activeTab === "graph" && (
            <motion.div key="graph" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.2 }}>
              <KnowledgeGraphPage />
            </motion.div>
          )}
          {activeTab === "monitoring" && (
            <motion.div key="monitoring" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.2 }}>
              <MonitoringPage />
            </motion.div>
          )}
          {activeTab === "submissions" && (
            <motion.div key="submissions" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.2 }}>
              <SubmissionsPage />
            </motion.div>
          )}

          {!["metrics", "monitoring", "graph", "submissions"].includes(activeTab) && (
            <motion.div key="analysis" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: 0.2 }}>
              <UploadZone
                file={docFile}
                onFileSelect={setDocFile}
                onAnalyze={handleAnalyze}
                loading={loading}
              />

              <AnimatePresence>
                {error && (
                  <motion.div
                    initial={{ opacity: 0, height: 0 }}
                    animate={{ opacity: 1, height: "auto" }}
                    exit={{ opacity: 0, height: 0 }}
                    style={{
                      background: "#2d1515", border: "1px solid #7f1d1d",
                      borderRadius: 10, padding: "12px 16px",
                      color: "#fca5a5", marginTop: 16, fontSize: 14,
                      overflow: "hidden"
                    }}
                  >
                    ⚠ {error}
                  </motion.div>
                )}
              </AnimatePresence>

              {report && (
                <motion.div
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.3, delay: 0.05 }}
                  style={{ marginTop: 32 }}
                >
                  {/* Sub-tabs for document/network */}
                  <div style={{
                    display: "flex", gap: 4, marginBottom: 20,
                    background: "#141621", borderRadius: 10,
                    padding: 3, width: "fit-content"
                  }}>
                    {["document", "network"].map(tab => {
                      const isActive = activeTab === tab
                      return (
                        <motion.button
                          key={tab}
                          onClick={() => setActiveTab(tab)}
                          whileTap={{ scale: 0.97 }}
                          style={{
                            position: "relative", padding: "8px 20px",
                            borderRadius: 8, border: "none", cursor: "pointer",
                            fontSize: 13, fontWeight: 500,
                            background: "transparent",
                            color: isActive ? "#fff" : "#94a3b8",
                            zIndex: 1
                          }}
                        >
                          {isActive && (
                            <motion.div
                              layoutId="sub-nav-pill"
                              transition={{ type: "spring", stiffness: 400, damping: 32 }}
                              style={{
                                position: "absolute", inset: 0,
                                background: "#6366f1", borderRadius: 8,
                                zIndex: -1
                              }}
                            />
                          )}
                          {tab === "document" ? "📄 Document Analysis" : "🌐 Network Analysis"}
                        </motion.button>
                      )
                    })}
                  </div>

                  <AnimatePresence mode="wait">
                    {activeTab === "document" && (
                      <motion.div key="doc-tab" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.15 }}>
                        <ReportCard     report={report.report} />
                        <LayerBreakdown report={report.report} />
                        <InvestigationPanel
                          investigation={report.report?.investigation}
                        />
                      </motion.div>
                    )}

                    {activeTab === "network" && netReport && (
                      <motion.div key="net-tab" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.15 }}>
                        <NetworkPanel data={netReport} />
                      </motion.div>
                    )}
                  </AnimatePresence>
                </motion.div>
              )}
            </motion.div>
          )}
        </AnimatePresence>
      </div>
    </div>
  )
}

function AppInner() {
  const { user, loading } = useAuth()
  if (loading) return (
    <div style={{
      minHeight: "100vh", background: "#0f1117",
      display: "flex", alignItems: "center",
      justifyContent: "center", flexDirection: "column", gap: 12
    }}>
      <motion.div
        style={{
          width: 36, height: 36, borderRadius: "50%",
          border: "3px solid #2d3148", borderTopColor: "#6366f1"
        }}
        animate={{ rotate: 360 }}
        transition={{ duration: 0.8, repeat: Infinity, ease: "linear" }}
      />
      <motion.div
        animate={{ opacity: [0.4, 1, 0.4] }}
        transition={{ duration: 1.5, repeat: Infinity }}
        style={{ color: "#64748b", fontSize: 14 }}
      >
        Loading TrustNet...
      </motion.div>
    </div>
  )
  return user ? <Dashboard /> : <LoginPage />
}

export default function App() {
  // Public route check — runs BEFORE any auth logic.
  // Visiting /apply shows the public uploader form, no login required.
  if (window.location.pathname === "/apply") {
    return <UploaderPage />
  }

  return (
    <AuthProvider>
      <AppInner />
    </AuthProvider>
  )
}