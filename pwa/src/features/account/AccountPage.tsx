import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { clsx } from 'clsx'
import {
  Bell,
  Camera,
  ChevronRight,
  CloudDownload,
  HardDrive,
  LogOut,
  type LucideIcon,
  Monitor,
  Moon,
  Pencil,
  ScanFace,
  ShieldCheck,
  Smartphone,
  Sun,
  Trash2,
  UserX,
} from 'lucide-react'
import { type ReactNode, useCallback, useRef, useState } from 'react'

import { PageHeader } from '../../components/AppShell'
import { Dialog } from '../../components/Dialog'
import { Sheet } from '../../components/Sheet'
import { Button, CtaButton, ErrorAlert, FieldLabel, Spinner, TextInput } from '../../components/ui'
import { applyTheme, readTheme, type Theme } from '../../lib/prefs'
import { approvalsQuery } from '../approvals/api'
import { type Device, fetchMe, meKey } from '../auth/api'
import { displayEmail } from '../auth/mcid'
import { useSession } from '../auth/session'
import { BackupSheet } from '../backup/BackupSheet'
import { myEventsQuery } from '../events/api'
import { notificationsQuery, unreadCount } from '../notifications/api'
import { cachedThumbnailCount, clearThumbnails } from '../photos/thumbnails'
import { avatarKey, revokeDevice, updateName, uploadAvatar, validateName } from './api'
import { Avatar } from './Avatar'
import { signedInDevices } from './devices'
import { DeleteAccountDialog, RemoveFaceDialog } from './LeaveDialogs'

/**
 * Figma ui / account page ("Profile"): avatar, name, e-mail and the theme
 * switch; the Joined events | Pending Approvals card; then grouped rows and
 * "Log out". Rows that need backend work are left out until it exists:
 * My Albums and Favorites (#144), Auto save, Auto-approve and the
 * notification switches (#145). Devices, face retake and the photo cache are
 * kept from the previous screen.
 *
 * Desktop: the same blocks in two columns.
 */
export function AccountPage() {
  const { me, signOut } = useSession()
  const queryClient = useQueryClient()
  const full = useQuery({ queryFn: fetchMe, queryKey: meKey })
  const events = useQuery(myEventsQuery())
  const pending = useQuery(approvalsQuery('pending'))
  const notifications = useQuery(notificationsQuery())
  const [editing, setEditing] = useState(false)
  const [signingOut, setSigningOut] = useState(false)
  const [leaving, setLeaving] = useState<'account' | 'face' | null>(null)
  const stay = useCallback(() => setLeaving(null), [])
  const [backingUp, setBackingUp] = useState(false)
  const fileInput = useRef<HTMLInputElement>(null)

  const avatar = useMutation({
    mutationFn: uploadAvatar,
    onSuccess: async () => {
      queryClient.removeQueries({ queryKey: avatarKey })
      await queryClient.invalidateQueries({ queryKey: meKey })
    },
  })

  const pendingCount = pending.data?.length ?? 0
  const unread = unreadCount(notifications.data)

  return (
    <>
      <PageHeader back="/" title="Profile" />
      <div className="rise-in px-6 pb-6 md:px-8 lg:grid lg:grid-cols-2 lg:items-start lg:gap-x-10">
        <div className="space-y-7">
          <section className="flex items-center justify-between gap-3">
            <div className="flex min-w-0 items-center gap-5">
              <button
                aria-label="Change profile photo"
                className="group relative shrink-0"
                disabled={avatar.isPending}
                onClick={() => fileInput.current?.click()}
                type="button"
              >
                <Avatar className="size-14" user={me} />
                <span className="bg-primary text-primary-foreground ring-background absolute -right-0.5 -bottom-0.5 flex size-5 items-center justify-center rounded-full ring-2 transition-transform group-hover:scale-110">
                  {avatar.isPending ? (
                    <Spinner className="size-3" />
                  ) : (
                    <Camera className="size-3" />
                  )}
                </span>
              </button>
              <input
                accept="image/*"
                className="hidden"
                onChange={(e) => {
                  const file = e.target.files?.[0]
                  e.target.value = ''
                  if (file) avatar.mutate(file)
                }}
                ref={fileInput}
                type="file"
              />
              <button
                className="group min-w-0 space-y-1.5 text-left"
                onClick={() => setEditing(true)}
                type="button"
              >
                <span className="text-foreground font-heading flex items-center gap-2 truncate text-2xl font-semibold">
                  <span className={clsx('truncate', !me?.name && 'text-muted-foreground')}>
                    {me?.name || 'Add your name'}
                  </span>
                  <Pencil className="text-muted-foreground size-4 shrink-0 opacity-60 transition-opacity group-hover:opacity-100" />
                </span>
                <span className="text-muted-foreground block truncate text-sm font-medium">
                  {displayEmail(me?.email)}
                </span>
              </button>
            </div>
            <ThemeSwitch />
          </section>
          {avatar.isError ? <ErrorAlert>{avatar.error.message}</ErrorAlert> : null}

          <section className="bg-background border-ring grid grid-cols-[1fr_auto_1fr] items-center rounded-md border py-3.5 text-center">
            <Stat label="Joined events" value={events.data?.length} />
            <span aria-hidden className="bg-ring h-[52px] w-px" />
            <Link className="rounded-md hover:opacity-80" search={{}} to="/approvals">
              <Stat
                accent
                label="Pending Approvals"
                value={pending.data ? pendingCount : undefined}
              />
            </Link>
          </section>

          <Group title="Photos">
            <LinkRow icon={ScanFace} title="Retake your face" to="/retake-face" />
            <button
              className="hover:bg-secondary/60 flex w-full items-center gap-2.5 px-5 py-4 text-left transition-colors"
              onClick={() => setBackingUp(true)}
              type="button"
            >
              <CloudDownload
                aria-hidden
                className="text-foreground size-[22px] shrink-0"
                strokeWidth={1.75}
              />
              <span className="text-foreground flex-1 text-lg font-medium">Backup</span>
              <ChevronRight aria-hidden className="text-foreground size-6" />
            </button>
            <ClearCacheRow />
          </Group>

          <Group title="Approvals">
            <LinkRow
              count={pendingCount}
              icon={ShieldCheck}
              search={{}}
              title="Photo approvals"
              to="/approvals"
            />
          </Group>
        </div>

        <div className="mt-7 space-y-7 lg:mt-0">
          <Group title="Notifications">
            <LinkRow count={unread} icon={Bell} title="All notifications" to="/notifications" />
          </Group>

          <Group
            hint="Only your most recent devices stay signed in. Signing in on a new one signs out the oldest."
            title="Signed-in devices"
          >
            {full.data ? (
              signedInDevices(full.data).map((device) => (
                <DeviceRow
                  current={device.id === full.data.sessions?.device_id}
                  device={device}
                  key={device.id}
                />
              ))
            ) : (
              <div className="text-muted-foreground flex justify-center py-5">
                <Spinner className="size-5" />
              </div>
            )}
          </Group>

          <Group title="More">
            <DangerRow icon={LogOut} onClick={() => setSigningOut(true)} title="Log out" />
          </Group>

          <Group title="Your data">
            <DangerRow icon={UserX} onClick={() => setLeaving('face')} title="Remove your face" />
            <DangerRow
              icon={Trash2}
              onClick={() => setLeaving('account')}
              title="Delete your account"
            />
          </Group>
        </div>
      </div>

      {editing ? (
        <EditProfileSheet
          email={me?.email ?? ''}
          name={me?.name ?? ''}
          onClose={() => setEditing(false)}
        />
      ) : null}
      {backingUp ? <BackupSheet onClose={() => setBackingUp(false)} /> : null}
      {leaving === 'face' ? <RemoveFaceDialog onClose={stay} /> : null}
      {leaving === 'account' ? <DeleteAccountDialog onClose={stay} /> : null}
      {signingOut ? (
        <Dialog
          footer={
            <>
              <Button onClick={() => setSigningOut(false)} variant="secondary">
                Cancel
              </Button>
              <Button onClick={() => void signOut()} variant="destructive">
                Log out
              </Button>
            </>
          }
          onClose={() => setSigningOut(false)}
          title="Are you sure you want to log out ?"
        />
      ) : null}
    </>
  )
}

/** Figma "theme" switch: a pale pill with the sun or the moon in its knob. */
function ThemeSwitch() {
  const [theme, setTheme] = useState<Theme>(readTheme)
  const dark = theme === 'dark'
  const Icon = dark ? Moon : Sun
  return (
    <button
      aria-checked={dark}
      aria-label="Dark theme"
      className="bg-secondary border-border relative h-7 w-[51px] shrink-0 rounded-full border transition-colors"
      onClick={() => {
        const next = dark ? 'light' : 'dark'
        applyTheme(next)
        setTheme(next)
      }}
      role="switch"
      type="button"
    >
      <span
        className={clsx(
          'bg-background text-primary absolute top-1/2 left-[2px] flex size-[24px] -translate-y-1/2 items-center justify-center rounded-full shadow-xs transition-transform duration-300 ease-[cubic-bezier(0.2,0.8,0.2,1)]',
          dark && 'translate-x-[22px]',
        )}
      >
        <Icon className="size-3.5" key={theme} style={{ animation: 'scale-in 260ms ease-out' }} />
      </span>
    </button>
  )
}

function Stat({
  accent,
  label,
  value,
}: {
  accent?: boolean
  label: string
  value: number | undefined
}) {
  return (
    <div className="space-y-1.5">
      <p
        className={clsx(
          'text-xl leading-5 font-bold tabular-nums',
          accent ? 'text-accent-foreground' : 'text-foreground',
        )}
      >
        {value ?? '–'}
      </p>
      <p className="text-muted-foreground text-sm font-semibold">{label}</p>
    </div>
  )
}

/** Figma settings group: a 20 px title over a muted, rounded list with inset dividers. */
function Group({ children, hint, title }: { children: ReactNode; hint?: string; title: string }) {
  return (
    <section className="space-y-2">
      <h2 className="text-foreground font-sans text-xl font-semibold">{title}</h2>
      <div className="bg-muted divide-border [&>*+*]:border-border overflow-hidden rounded-lg [&>*+*]:border-t">
        {children}
      </div>
      {hint ? <p className="text-muted-foreground px-1 text-xs">{hint}</p> : null}
    </section>
  )
}

/** Figma row: icon, an 18 px label, an optional count, a chevron. */
function LinkRow({
  count,
  icon: Icon,
  search,
  title,
  to,
}: {
  count?: number
  icon: LucideIcon
  search?: Record<string, never>
  title: string
  to: '/approvals' | '/notifications' | '/retake-face'
}) {
  return (
    <Link
      className="hover:bg-secondary/60 flex items-center gap-2.5 px-5 py-4 transition-colors"
      search={search}
      to={to}
    >
      <Icon aria-hidden className="text-foreground size-[22px] shrink-0" strokeWidth={1.75} />
      <span className="text-foreground flex-1 text-lg font-medium">
        {title}
        {count ? <span className="text-muted-foreground"> ({count})</span> : null}
      </span>
      <ChevronRight aria-hidden className="text-foreground size-6" />
    </Link>
  )
}

/** Figma "Log out" row: what it opens cannot be undone, or ends the session. */
function DangerRow({
  icon: Icon,
  onClick,
  title,
}: {
  icon: LucideIcon
  onClick: () => void
  title: string
}) {
  return (
    <button
      className="hover:bg-secondary/60 flex w-full items-center gap-2.5 px-5 py-4 text-left transition-colors"
      onClick={onClick}
      type="button"
    >
      <Icon aria-hidden className="text-destructive size-[22px] shrink-0" strokeWidth={1.75} />
      <span className="text-destructive flex-1 text-lg font-medium">{title}</span>
      <ChevronRight aria-hidden className="text-foreground size-6" />
    </button>
  )
}

/** Icon, title and a muted line, for the device and cache rows. */
function RowContent({
  icon: Icon,
  subtitle,
  title,
  trailing,
}: {
  icon: LucideIcon
  subtitle: string
  title: string
  trailing: ReactNode
}) {
  return (
    <>
      <Icon aria-hidden className="text-foreground size-[22px] shrink-0" strokeWidth={1.75} />
      <span className="min-w-0 flex-1">
        <span className="text-foreground block truncate text-lg font-medium">{title}</span>
        <span className="text-muted-foreground block truncate text-xs">{subtitle}</span>
      </span>
      {trailing}
    </>
  )
}

function DeviceRow({ current, device }: { current: boolean; device: Device }) {
  const queryClient = useQueryClient()
  const [confirm, setConfirm] = useState(false)
  const revoke = useMutation({
    mutationFn: () => revokeDevice(device.id),
    onSuccess: async () => {
      setConfirm(false)
      await queryClient.invalidateQueries({ queryKey: meKey })
    },
  })
  const mobile = /iOS|iPhone|iPad|Android/i.test(device.device_name)

  return (
    <div className="flex items-center gap-2.5 px-5 py-4">
      <RowContent
        icon={mobile ? Smartphone : Monitor}
        subtitle={current ? 'This device' : device.device_type === 'web' ? 'Browser' : 'Mobile app'}
        title={device.device_name}
        trailing={
          current ? (
            <span className="border-success/30 bg-success/10 text-success rounded-full border px-2 py-0.5 text-[11px] font-semibold">
              Active
            </span>
          ) : (
            <Button onClick={() => setConfirm(true)} size="sm" variant="ghost">
              Sign out
            </Button>
          )
        }
      />
      {confirm ? (
        <Dialog
          description={`${device.device_name} will be signed out of your account.`}
          footer={
            <>
              <Button
                disabled={revoke.isPending}
                onClick={() => setConfirm(false)}
                variant="secondary"
              >
                Cancel
              </Button>
              <Button
                loading={revoke.isPending}
                onClick={() => revoke.mutate()}
                variant="destructive"
              >
                Sign out
              </Button>
            </>
          }
          onClose={() => !revoke.isPending && setConfirm(false)}
          title="Sign out this device?"
        >
          {revoke.isError ? <ErrorAlert>{revoke.error.message}</ErrorAlert> : null}
        </Dialog>
      ) : null}
    </div>
  )
}

function ClearCacheRow() {
  const [count, setCount] = useState(cachedThumbnailCount)
  return (
    <button
      className="hover:bg-secondary/60 flex w-full items-center gap-2.5 px-5 py-4 text-left transition-colors disabled:opacity-60"
      disabled={count === 0}
      onClick={() => {
        clearThumbnails()
        setCount(0)
      }}
      type="button"
    >
      <RowContent
        icon={HardDrive}
        subtitle={
          count
            ? `${count} photo preview${count === 1 ? '' : 's'} kept on this device`
            : 'Nothing kept right now'
        }
        title="Clear photo cache"
        trailing={<span />}
      />
    </button>
  )
}

/** Figma "Edit profile" sheet: the e-mail (read only) and the name, then Save changes. */
function EditProfileSheet({
  email,
  name,
  onClose,
}: {
  email: string
  name: string
  onClose: () => void
}) {
  const queryClient = useQueryClient()
  const [value, setValue] = useState(name)
  const [error, setError] = useState<null | string>(null)
  const save = useMutation({
    mutationFn: updateName,
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: meKey })
      onClose()
    },
  })

  const submit = () => {
    const problem = validateName(value)
    setError(problem)
    if (!problem) save.mutate(value)
  }

  return (
    <Sheet
      description="Make changes to your profile here. Click save when you’re done."
      footer={<CtaButton label="Save changes" loading={save.isPending} onClick={submit} />}
      onClose={() => !save.isPending && onClose()}
      title="Edit profile"
    >
      <form
        className="space-y-4"
        noValidate
        onSubmit={(e) => {
          e.preventDefault()
          submit()
        }}
      >
        <div>
          <FieldLabel htmlFor="profile-email">Email</FieldLabel>
          <TextInput disabled id="profile-email" readOnly value={displayEmail(email)} />
        </div>
        <div>
          <FieldLabel htmlFor="display-name">Name</FieldLabel>
          <TextInput
            autoComplete="name"
            autoFocus
            error={error}
            id="display-name"
            maxLength={100}
            onChange={(e) => setValue(e.target.value)}
            placeholder="Your name"
            value={value}
          />
        </div>
        {save.isError ? <ErrorAlert>{save.error.message}</ErrorAlert> : null}
      </form>
    </Sheet>
  )
}
