import React, { useCallback, useEffect, useState } from 'react'

interface VaidhCrestProps {
  className?: string
}

export const VaidhCrest: React.FC<VaidhCrestProps> = ({
  className = 'h-9 w-9 shrink-0 text-vaidh-crest',
}) => (
  <svg viewBox="0 0 40 40" className={className} fill="none" aria-hidden="true">
    <circle cx="20" cy="20" r="18" stroke="currentColor" strokeWidth="1.25" />
    <circle
      cx="20"
      cy="20"
      r="14.5"
      stroke="currentColor"
      strokeWidth="0.7"
      strokeDasharray="1.8 1.8"
    />
    <path
      d="M20 9v21M13 15h14M13 15l-2.6 6.2a2.9 2.9 0 0 0 5.2 0L13 15ZM27 15l-2.6 6.2a2.9 2.9 0 0 0 5.2 0L27 15ZM15.5 30h9"
      stroke="currentColor"
      strokeWidth="1.25"
      strokeLinecap="round"
      strokeLinejoin="round"
    />
  </svg>
)

interface SplashScreenProps {
  subtitle?: string
  durationMs?: number
  onDone: () => void
}

export const SplashScreen: React.FC<SplashScreenProps> = ({
  subtitle = 'Legal Case Workbench',
  durationMs = 1900,
  onDone,
}) => {
  const [fading, setFading] = useState(false)

  const dismiss = useCallback(() => {
    setFading((prev) => (prev ? prev : true))
  }, [])

  useEffect(() => {
    const showTimer = window.setTimeout(() => {
      setFading(true)
    }, durationMs)
    return () => window.clearTimeout(showTimer)
  }, [durationMs])

  useEffect(() => {
    if (!fading) return
    const exitTimer = window.setTimeout(onDone, 520)
    return () => window.clearTimeout(exitTimer)
  }, [fading, onDone])

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape' || e.key === 'Enter' || e.key === ' ') {
        e.preventDefault()
        dismiss()
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [dismiss])

  return (
    <div
      role="status"
      aria-live="polite"
      aria-label="VAIDH Legal Case Workbench loading"
      onClick={dismiss}
      className={`fixed inset-0 z-[100] flex cursor-pointer select-none items-center justify-center overflow-hidden bg-vaidh-navyHover transition-opacity duration-500 ease-out ${
        fading ? 'pointer-events-none opacity-0' : 'opacity-100'
      }`}
      style={{
        backgroundImage:
          'radial-gradient(circle at 50% 42%, #1B357E 0%, #142862 52%, #0B173B 100%)',
      }}
    >
      {/* Subtle architectural concentric watermark rings */}
      <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
        <div className="h-[460px] w-[460px] rounded-full border border-white/[0.06]" />
        <div className="absolute h-[660px] w-[660px] rounded-full border border-dashed border-white/[0.05] motion-reduce:animate-none" />
      </div>

      {/* Centered brand lockup */}
      <div
        className={`relative flex flex-col items-center px-6 text-center transition-transform duration-500 ease-out ${
          fading ? 'scale-[0.98]' : 'scale-100'
        }`}
      >
        <div className="splash-logo-in relative flex h-28 w-28 items-center justify-center rounded-full border border-white/20 bg-white/[0.06] shadow-[0_12px_48px_rgba(9,18,46,0.42)] backdrop-blur-[2px]">
          <VaidhCrest className="h-20 w-20 text-[#FAF9F6]" />
        </div>

        <h1 className="splash-text-in mt-8 font-serif text-5xl font-medium tracking-[0.28em] text-[#FAF9F6] pl-[0.28em] sm:text-6xl">
          VAIDH
        </h1>

        <div className="splash-rule-in mt-5 flex items-center justify-center gap-3">
          <span className="h-px w-12 bg-gradient-to-r from-transparent to-white/45" />
          <span className="h-1.5 w-1.5 rotate-45 border border-white/60" />
          <span className="h-px w-12 bg-gradient-to-l from-transparent to-white/45" />
        </div>

        <p className="splash-sub-in mt-4 text-[13px] font-medium uppercase tracking-[0.24em] pl-[0.24em] text-blue-100/90 sm:text-sm">
          {subtitle}
        </p>

        {/* Minimal loading hairline */}
        <div className="splash-sub-in mt-10 h-[2px] w-44 overflow-hidden rounded-full bg-white/15">
          <div
            className="splash-progress-bar h-full rounded-full bg-[#FAF9F6]/90"
            style={{ animationDuration: `${durationMs}ms` }}
          />
        </div>
      </div>

      <span className="pointer-events-none absolute bottom-7 text-[11px] tracking-[0.14em] text-blue-100/45">
        Click anywhere to continue
      </span>
    </div>
  )
}
