import { motion } from "framer-motion"
import { cardHover } from "./variants"

/**
 * Drop-in replacement for a plain <div> card.
 * Adds: entrance fade+slide, hover lift, smooth shadow.
 * Usage: <AnimatedCard className="..." style={{...}}>{children}</AnimatedCard>
 */
export default function AnimatedCard({
  children,
  className = "",
  style = {},
  delay = 0,
  tilt = false,
  onClick,
  ...props
}) {
  return (
    <motion.div
      className={className}
      style={{ ...style, cursor: onClick ? "pointer" : style.cursor }}
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, delay, ease: [0.21, 0.47, 0.32, 0.98] }}
      whileHover={
        tilt
          ? { scale: 1.015, y: -2 }
          : { scale: 1.012, y: -2, boxShadow: "0 8px 24px rgba(0,0,0,0.25)" }
      }
      whileTap={onClick ? { scale: 0.99 } : undefined}
      onClick={onClick}
      {...props}
    >
      {children}
    </motion.div>
  )
}