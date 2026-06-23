import { useEffect, useRef } from "react"
import { motion, useInView, useMotionValue, useSpring, useTransform } from "framer-motion"

/**
 * Animates a number counting up from 0 to `value` when it scrolls into view.
 * Usage: <CountUp value={24} /> or <CountUp value={87.82} decimals={2} suffix="/100" />
 */
export default function CountUp({
  value,
  decimals = 0,
  prefix = "",
  suffix = "",
  duration = 1.2,
  style = {}
}) {
  const ref       = useRef(null)
  const isInView  = useInView(ref, { once: true, margin: "-40px" })
  const motionVal = useMotionValue(0)
  const spring    = useSpring(motionVal, { duration: duration * 1000, bounce: 0 })
  const display   = useTransform(spring, (v) => v.toFixed(decimals))

  useEffect(() => {
    if (isInView) motionVal.set(value)
  }, [isInView, value])

  return (
    <motion.span ref={ref} style={style}>
      {prefix}<motion.span>{display}</motion.span>{suffix}
    </motion.span>
  )
}