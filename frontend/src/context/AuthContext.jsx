import { createContext, useContext, useState, useEffect } from "react"
import axios from "axios"

const AuthContext = createContext(null)
const API = "http://127.0.0.1:8000"

export function AuthProvider({ children }) {
  const [user,    setUser]    = useState(null)
  const [token,   setToken]   = useState(localStorage.getItem("trustnet_token"))
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (token) {
      axios.get(`${API}/auth/me`, {
        headers: { Authorization: `Bearer ${token}` }
      })
      .then(r => setUser(r.data))
      .catch(() => { setToken(null); localStorage.removeItem("trustnet_token") })
      .finally(() => setLoading(false))
    } else {
      setLoading(false)
    }
  }, [token])

  async function login(email, password) {
    const form = new URLSearchParams()
    form.append("username", email)
    form.append("password", password)
    const res = await axios.post(`${API}/auth/login`, form, {
      headers: { "Content-Type": "application/x-www-form-urlencoded" }
    })
    const t = res.data.access_token
    setToken(t)
    localStorage.setItem("trustnet_token", t)
    const me = await axios.get(`${API}/auth/me`, {
      headers: { Authorization: `Bearer ${t}` }
    })
    setUser(me.data)
    return me.data
  }

  function logout() {
    setToken(null)
    setUser(null)
    localStorage.removeItem("trustnet_token")
  }

  return (
    <AuthContext.Provider value={{ user, token, login, logout, loading }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  return useContext(AuthContext)
}