import { Icon } from '../../components/icons'
import { MC_LOGO_WHITE } from '../../lib/images'

/**
 * Port of features/splash/presentation/pages/splash_screen.dart. The 2.5 s
 * entrance is the same staged sequence: logo (0-40 %), progress (30-70 %),
 * footer (60-100 %).
 */
export function SplashScreen() {
  return (
    <div className="bg-splash relative flex min-h-dvh flex-col overflow-hidden">
      <Glows />
      <div className="pt-safe pb-safe relative flex flex-1 flex-col items-center p-6">
        <div className="flex-[3]" />
        <div style={{ animation: 'splash-logo 1000ms cubic-bezier(0.215, 0.61, 0.355, 1) both' }}>
          <SplashLogo />
        </div>
        <div className="flex-[2]" />
        <div
          style={{
            animation: 'splash-progress 1000ms cubic-bezier(0.215, 0.61, 0.355, 1) 750ms both',
          }}
        >
          <div className="bg-surface-high relative h-[3px] w-[120px] overflow-hidden rounded-full">
            <div className="animate-linear-indeterminate bg-primary-accent absolute inset-y-0 left-0 w-full rounded-full" />
          </div>
        </div>
        <div className="flex-[3]" />
        <p
          className="t-label-medium text-hint-text text-center tracking-[1.5px]"
          style={{ animation: 'fade-in 1000ms ease-in 1500ms both' }}
        >
          by Micro Club
        </p>
        <div className="h-6" />
      </div>
    </div>
  )
}

function SplashLogo() {
  return (
    <div className="flex flex-col items-center">
      <img alt="Micro Club" className="h-[72px] w-[132px] object-contain" src={MC_LOGO_WHITE} />
      <p className="t-body-medium text-subtitle-text mt-2 text-center">
        Your moments, found automatically
      </p>
    </div>
  )
}

/** The two RadialGradient glows (radius 0.6 of the shortest side, accent at 10 %). */
function Glows() {
  const glow = (at: string) =>
    `radial-gradient(circle calc(var(--w) * 0.6) at ${at}, rgb(110 86 248 / 0.1), transparent)`
  return (
    <div
      aria-hidden
      className="pointer-events-none absolute inset-0"
      style={{ background: `${glow('0 0')}, ${glow('100% 100%')}` }}
    />
  )
}

/** _buildOfflineScreen: shown when the session can't be loaded (no network, server down). */
export function OfflineScreen({ onRetry }: { onRetry: () => void }) {
  return (
    <div className="bg-splash pt-safe pb-safe flex min-h-dvh items-center justify-center p-8">
      <div className="flex flex-col items-center text-center">
        <SplashLogo />
        <div className="h-8" />
        <Icon
          className="text-primary-accent/70"
          name="wifiOffRounded"
          style={{ height: 'calc(var(--icon-size) * 3)', width: 'calc(var(--icon-size) * 3)' }}
        />
        <div className="h-6" />
        <h1 className="t-headline-small text-primary-text">No Internet Connection</h1>
        <p className="t-body-small text-secondary-text mt-2">
          Please check your connection and try again.
        </p>
        <div className="h-8" />
        <button
          className="bg-primary-accent text-primary-text t-label-large flex items-center gap-2 rounded-sm px-8 py-4"
          onClick={onRetry}
          type="button"
        >
          <Icon name="refresh" size={18} />
          Retry
        </button>
      </div>
    </div>
  )
}
