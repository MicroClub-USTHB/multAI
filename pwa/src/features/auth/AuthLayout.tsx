import type { ReactNode } from 'react'

export function AuthLayout({
  children,
  subtitle,
  title,
}: {
  children: ReactNode
  subtitle: string
  title: string
}) {
  return (
    <div className="pt-safe pb-safe mx-auto flex min-h-dvh max-w-md flex-col px-6">
      <div className="flex flex-col items-center gap-4 pt-14 pb-10 text-center">
        <img
          alt=""
          className="shadow-brand/20 size-20 rounded-3xl shadow-lg"
          src="/pwa-192x192.png"
        />
        <div>
          <h1 className="text-2xl font-bold">{title}</h1>
          <p className="text-muted mt-1 text-sm">{subtitle}</p>
        </div>
      </div>
      {children}
    </div>
  )
}
