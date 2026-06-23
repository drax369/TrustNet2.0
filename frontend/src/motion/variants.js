// ─── Shared Framer Motion presets ──────────────────────────────────────
// Keep these subtle — banking tool, not a portfolio site.

export const fadeUp = {
  hidden:  { opacity: 0, y: 14 },
  visible: { opacity: 1, y: 0 }
}

export const fadeIn = {
  hidden:  { opacity: 0 },
  visible: { opacity: 1 }
}

export const scaleIn = {
  hidden:  { opacity: 0, scale: 0.96 },
  visible: { opacity: 1, scale: 1 }
}

// Stagger container — wraps a list of children, each animates
// in slightly after the previous one
export const staggerContainer = {
  hidden:  { opacity: 0 },
  visible: {
    opacity: 1,
    transition: {
      staggerChildren: 0.06,
      delayChildren:   0.05
    }
  }
}

export const staggerItem = {
  hidden:  { opacity: 0, y: 12 },
  visible: {
    opacity: 1,
    y: 0,
    transition: { duration: 0.35, ease: [0.21, 0.47, 0.32, 0.98] }
  }
}

// Standard page-level transition
export const pageTransition = {
  initial: { opacity: 0, y: 8 },
  animate: { opacity: 1, y: 0 },
  exit:    { opacity: 0, y: -8 },
  transition: { duration: 0.25, ease: "easeOut" }
}

// Card hover — subtle lift, no rotation by default
export const cardHover = {
  rest: {
    scale: 1, y: 0,
    boxShadow: "0 0px 0px rgba(0,0,0,0)"
  },
  hover: {
    scale: 1.012, y: -2,
    boxShadow: "0 8px 24px rgba(0,0,0,0.25)",
    transition: { duration: 0.18, ease: "easeOut" }
  }
}

// Card with subtle 3D tilt — use sparingly (risk score gauge, key cards)
export const cardTilt = {
  rest:  { rotateX: 0, rotateY: 0, scale: 1 },
  hover: {
    scale: 1.015,
    transition: { duration: 0.2, ease: "easeOut" }
  }
}

// Button press feedback
export const buttonTap = {
  rest:    { scale: 1 },
  tap:     { scale: 0.96 },
  hover:   { scale: 1.02 }
}

// Risk badge pulse for HIGH RISK alerts
export const pulseAlert = {
  animate: {
    boxShadow: [
      "0 0 0 0 rgba(239,68,68,0.4)",
      "0 0 0 8px rgba(239,68,68,0)",
    ],
    transition: {
      duration: 1.6,
      repeat: Infinity,
      ease: "easeOut"
    }
  }
}

// Common viewport settings for scroll-triggered reveals
export const viewportOnce = { once: true, amount: 0.2 }