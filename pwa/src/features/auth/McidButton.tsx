import { mcidLoginUrl } from './mcid'

/** The MCID fingerprint mark, as on the staff site. */
function McidMark() {
  const stroke = { strokeLinecap: 'round', strokeLinejoin: 'round', strokeWidth: 12 } as const
  return (
    <svg aria-hidden="true" className="size-[18px]" fill="none" viewBox="0 0 120 120">
      <path
        d="M 38 100 A 22 22 0 0 1 16 78 V 60 A 44 44 0 0 1 104 60 V 78 A 22 22 0 0 1 82 100"
        stroke="currentColor"
        {...stroke}
      />
      <path d="M 38 82 V 60 A 22 22 0 0 1 82 60 V 82" stroke="#4f46e5" {...stroke} />
      <path d="M 60 56 V 100" stroke="currentColor" {...stroke} />
    </svg>
  )
}

/** A link, not a button: it leaves the app for MCID. */
export function McidButton({ label = 'Continue with MCID' }: { label?: string }) {
  return (
    <a
      className="border-border bg-background text-foreground active:bg-muted flex h-12 w-full items-center justify-center gap-2.5 rounded-xl border text-[15px] font-semibold transition-all focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#4f46e5] active:scale-[0.99]"
      href={mcidLoginUrl()}
    >
      <McidMark />
      {label}
    </a>
  )
}

export function OrDivider() {
  return (
    <div className="text-muted-foreground my-5 flex items-center gap-3 text-xs">
      <span className="bg-border h-px flex-1" />
      or
      <span className="bg-border h-px flex-1" />
    </div>
  )
}
