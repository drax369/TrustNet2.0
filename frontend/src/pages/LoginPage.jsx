import { useState } from "react"
import { motion, AnimatePresence } from "framer-motion"
import { useAuth } from "../context/AuthContext"

const ROLE_COLOURS = {
  bank_officer:  "#6366f1",
  fraud_analyst: "#f59e0b",
  auditor:       "#22c55e",
  system_admin:  "#ef4444"
}

const DEMO_USERS = [
  { role: "bank_officer",  email: "officer@trustnet.com",  pass: "Officer@123",  label: "Bank Officer" },
  { role: "fraud_analyst", email: "analyst@trustnet.com",  pass: "Analyst@123",  label: "Fraud Analyst" },
  { role: "auditor",       email: "auditor@trustnet.com",  pass: "Auditor@123",  label: "Auditor" },
  { role: "system_admin",  email: "admin@trustnet.com",    pass: "Admin@123",    label: "System Admin" },
]

export default function LoginPage() {
  const { login }               = useAuth()
  const [email,    setEmail]    = useState("")
  const [password, setPassword] = useState("")
  const [error,    setError]    = useState("")
  const [loading,  setLoading]  = useState(false)

  async function handleLogin(e) {
    e.preventDefault()
    setLoading(true)
    setError("")
    try {
      await login(email, password)
    } catch (err) {
      setError(
        err.response?.data?.detail || "Login failed. Check your credentials."
      )
    } finally {
      setLoading(false)
    }
  }

  return (
    <div style={{
      minHeight: "100vh", background: "#0f1117",
      display: "flex", alignItems: "center",
      justifyContent: "center", padding: 24
    }}>
      <motion.div
        style={{ width: "100%", maxWidth: 420 }}
        initial={{ opacity: 0, y: 16 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5, ease: [0.21, 0.47, 0.32, 0.98] }}
      >

        {/* Logo */}
        <motion.div
          style={{ textAlign: "center", marginBottom: 40 }}
          initial={{ opacity: 0, y: -8 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4, delay: 0.05 }}
        >
          <motion.div
            style={{
              width: 56, height: 56, margin: "0 auto 16px",
              background: "linear-gradient(135deg, #6366f1, #8b5cf6)",
              borderRadius: 14, display: "flex",
              alignItems: "center", justifyContent: "center",
              fontSize: 26
            }}
            initial={{ scale: 0.8, rotate: -8, opacity: 0 }}
            animate={{ scale: 1, rotate: 0, opacity: 1 }}
            transition={{ duration: 0.5, delay: 0.1, ease: "easeOut" }}
            whileHover={{ scale: 1.06, rotate: 3 }}
          >
            🛡️
          </motion.div>
          <div style={{
            fontSize: 24, fontWeight: 700, color: "#fff", marginBottom: 6
          }}>TrustNet</div>
          <div style={{ fontSize: 13, color: "#64748b" }}>
            AI-Powered Fraud Detection Platform
          </div>
        </motion.div>

        {/* Login card */}
        <motion.div
          style={{
            background: "#1a1d27",
            border: "1px solid #2d3148",
            borderRadius: 16, padding: 32
          }}
          initial={{ opacity: 0, y: 14, scale: 0.98 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          transition={{ duration: 0.4, delay: 0.15, ease: "easeOut" }}
        >
          <div style={{
            fontSize: 15, fontWeight: 500,
            color: "#e2e8f0", marginBottom: 24
          }}>
            Sign in to your account
          </div>

          <form onSubmit={handleLogin}>
            {/* Email */}
            <div style={{ marginBottom: 16 }}>
              <label style={{
                fontSize: 12, color: "#94a3b8",
                display: "block", marginBottom: 6
              }}>
                Email address
              </label>
              <motion.input
                type="email"
                value={email}
                onChange={e => setEmail(e.target.value)}
                placeholder="officer@trustnet.com"
                required
                style={{
                  width: "100%", padding: "10px 14px",
                  background: "#141621",
                  border: "1px solid #2d3148",
                  borderRadius: 8, color: "#e2e8f0",
                  fontSize: 14, outline: "none",
                  boxSizing: "border-box"
                }}
                whileFocus={{
                  borderColor: "#6366f1",
                  boxShadow: "0 0 0 3px rgba(99,102,241,0.15)"
                }}
                transition={{ duration: 0.15 }}
              />
            </div>

            {/* Password */}
            <div style={{ marginBottom: 24 }}>
              <label style={{
                fontSize: 12, color: "#94a3b8",
                display: "block", marginBottom: 6
              }}>
                Password
              </label>
              <motion.input
                type="password"
                value={password}
                onChange={e => setPassword(e.target.value)}
                placeholder="••••••••"
                required
                style={{
                  width: "100%", padding: "10px 14px",
                  background: "#141621",
                  border: "1px solid #2d3148",
                  borderRadius: 8, color: "#e2e8f0",
                  fontSize: 14, outline: "none",
                  boxSizing: "border-box"
                }}
                whileFocus={{
                  borderColor: "#6366f1",
                  boxShadow: "0 0 0 3px rgba(99,102,241,0.15)"
                }}
                transition={{ duration: 0.15 }}
              />
            </div>

            {/* Error */}
            <AnimatePresence>
              {error && (
                <motion.div
                  initial={{ opacity: 0, height: 0, marginBottom: 0 }}
                  animate={{ opacity: 1, height: "auto", marginBottom: 16 }}
                  exit={{ opacity: 0, height: 0, marginBottom: 0 }}
                  transition={{ duration: 0.2 }}
                  style={{
                    background: "#2d1515",
                    border: "1px solid #7f1d1d",
                    borderRadius: 8, padding: "10px 14px",
                    color: "#fca5a5", fontSize: 13,
                    overflow: "hidden"
                  }}
                >
                  {error}
                </motion.div>
              )}
            </AnimatePresence>

            {/* Submit */}
            <motion.button
              type="submit"
              disabled={loading}
              style={{
                width: "100%", padding: 13,
                background: loading
                  ? "#1e2235"
                  : "linear-gradient(135deg, #6366f1, #8b5cf6)",
                color: loading ? "#475569" : "#fff",
                border: "none", borderRadius: 8,
                fontSize: 14, fontWeight: 600,
                cursor: loading ? "not-allowed" : "pointer"
              }}
              whileHover={!loading ? { scale: 1.015, boxShadow: "0 6px 20px rgba(99,102,241,0.35)" } : {}}
              whileTap={!loading ? { scale: 0.97 } : {}}
              transition={{ duration: 0.15 }}
            >
              <AnimatePresence mode="wait">
                {loading ? (
                  <motion.span
                    key="loading"
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    exit={{ opacity: 0 }}
                    style={{ display: "inline-flex", alignItems: "center", gap: 8, justifyContent: "center", width: "100%" }}
                  >
                    <motion.span
                      style={{
                        width: 14, height: 14, borderRadius: "50%",
                        border: "2px solid #475569",
                        borderTopColor: "#94a3b8",
                        display: "inline-block"
                      }}
                      animate={{ rotate: 360 }}
                      transition={{ duration: 0.7, repeat: Infinity, ease: "linear" }}
                    />
                    Signing in...
                  </motion.span>
                ) : (
                  <motion.span
                    key="idle"
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    exit={{ opacity: 0 }}
                  >
                    Sign in
                  </motion.span>
                )}
              </AnimatePresence>
            </motion.button>
          </form>
        </motion.div>

        {/* Demo credentials */}
        <motion.div
          style={{
            marginTop: 24, background: "#1a1d27",
            border: "1px solid #2d3148",
            borderRadius: 12, padding: 16
          }}
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.4, delay: 0.25, ease: "easeOut" }}
        >
          <div style={{
            fontSize: 11, color: "#64748b",
            textTransform: "uppercase",
            letterSpacing: "0.06em", marginBottom: 12
          }}>
            Demo credentials
          </div>

          <motion.div
            initial="hidden"
            animate="visible"
            variants={{
              visible: { transition: { staggerChildren: 0.05, delayChildren: 0.3 } }
            }}
          >
            {DEMO_USERS.map(u => (
              <motion.div
                key={u.role}
                onClick={() => { setEmail(u.email); setPassword(u.pass) }}
                variants={{
                  hidden:  { opacity: 0, x: -8 },
                  visible: { opacity: 1, x: 0 }
                }}
                style={{
                  display: "flex", alignItems: "center",
                  gap: 10, padding: "8px 10px",
                  borderRadius: 8, cursor: "pointer",
                  marginBottom: 4
                }}
                whileHover={{ background: "#141621", x: 2 }}
                whileTap={{ scale: 0.985 }}
                transition={{ duration: 0.15 }}
              >
                <motion.div
                  style={{
                    width: 8, height: 8, borderRadius: "50%",
                    background: ROLE_COLOURS[u.role], flexShrink: 0
                  }}
                  whileHover={{ scale: 1.4 }}
                />
                <div style={{ flex: 1 }}>
                  <div style={{ fontSize: 12, fontWeight: 500, color: "#e2e8f0" }}>
                    {u.label}
                  </div>
                  <div style={{ fontSize: 11, color: "#64748b" }}>
                    {u.email}
                  </div>
                </div>
                <div style={{ fontSize: 11, color: "#475569" }}>
                  click to fill
                </div>
              </motion.div>
            ))}
          </motion.div>
        </motion.div>
      </motion.div>
    </div>
  )
}