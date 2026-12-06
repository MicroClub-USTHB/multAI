import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { clsx } from 'clsx'
import {
  Bell,
  Camera,
  ChevronRight,
  HardDrive,
  LogOut,
  Monitor,
  Pencil,
  ScanFace,
  ShieldCheck,
  Smartphone,
} from 'lucide-react'
import { type ReactNode, useRef, useState } from 'react'

import { PageHeader } from '../../components/AppShell'
import { Dialog } from '../../components/Dialog'
import { Button, ErrorAlert, FieldLabel, Spinner, TextInput } from '../../components/ui'
import { approvalsQuery } from '../approvals/api'
import { type Device, fetchMe, meKey } from '../auth/api'
import { displayEmail } from '../auth/mcid'
import { useSession } from '../auth/session'
import { notificationsQuery, unreadCount } from '../notifications/api'
import { cachedThumbnailCount, clearThumbnails } from '../photos/thumbnails'
import { avatarKey, revokeDevice, updateName, uploadAvatar, validateName } from './api'
import { Avatar } from './Avatar'
import { signedInDevices } from './devices'

/** Account tab (account_screen.dart): profile, activity, devices, storage, sign-out. */
export function AccountPage() {
  const { me, signOut } = useSession()
  const queryClient = useQueryClient()
  const full = useQuery({ queryFn: fetchMe, queryKey: meKey })
  const pending = useQuery(approvalsQuery('pending'))
  const notifications = useQuery(notificationsQuery())
  const [editing, setEditing] = useState(false)
  const [signingOut, setSigningOut] = useState(false)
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
      <PageHeader subtitle="Your profile, devices and storage." title="Account" />
      <div className="rise-in space-y-6 px-6 pb-6 md:max-w-2xl lg:grid lg:max-w-none lg:grid-cols-2 lg:items-start lg:gap-6 lg:space-y-0">
        <section className="bg-card border-border rounded-2xl border p-4 md:rounded-xl md:p-5">
          <div className="flex items-center gap-4">
            <button
              aria-label="Change profile photo"
              className="relative shrink-0"
              disabled={avatar.isPending}
              onClick={() => fileInput.current?.click()}
              type="button"
            >
              <Avatar className="size-16 text-2xl" user={me} />
              <span className="bg-primary text-primary-foreground ring-card absolute -right-0.5 -bottom-0.5 flex size-6 items-center justify-center rounded-full ring-2">
                {avatar.isPending ? <Spinner className="size-3" /> : <Camera className="size-3" />}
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
            <div className="min-w-0 flex-1">
              <p className={clsx('truncate font-semibold', !me?.name && 'text-muted-foreground')}>
                {me?.name || 'Add your name'}
              </p>
              <p className="text-muted-foreground truncate text-sm">{displayEmail(me?.email)}</p>
            </div>
            <Button
              aria-label="Edit name"
              className="size-9 px-0"
              onClick={() => setEditing(true)}
              variant="ghost"
            >
              <Pencil className="size-4" />
            </Button>
          </div>
          {avatar.isError ? <ErrorAlert className="mt-3">{avatar.error.message}</ErrorAlert> : null}
        </section>

        <Section title="Activity">
          <RowLink
            badge={pendingCount}
            icon={ShieldCheck}
            search={{}}
            subtitle="Photos waiting for your OK"
            title="Photo approvals"
            to="/approvals"
          />
          <RowLink
            badge={unread}
            icon={Bell}
            subtitle="Photos you're in, invites and news"
            title="Notifications"
            to="/notifications"
          />
        </Section>

        <Section
          hint="Missing from photos you're in, or in photos of someone else? Take new photos of your face and we'll look again."
          title="Face recognition"
        >
          <RowLink
            icon={ScanFace}
            subtitle="Replace the photos we recognise you with"
            title="Retake your face"
            to="/retake-face"
          />
        </Section>

        <Section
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
        </Section>

        <Section title="Storage">
          <ClearCacheRow />
        </Section>

        <Button
          className="w-full md:w-auto md:px-5 lg:justify-self-start"
          onClick={() => setSigningOut(true)}
          variant="outline"
        >
          <LogOut className="size-4" />
          Sign out
        </Button>
      </div>

      {editing ? <EditNameDialog name={me?.name ?? ''} onClose={() => setEditing(false)} /> : null}
      {signingOut ? (
        <Dialog
          description="You'll need your e-mail and password to sign back in."
          footer={
            <>
              <Button onClick={() => setSigningOut(false)} variant="outline">
                Cancel
              </Button>
              <Button onClick={() => void signOut()} variant="destructive">
                Sign out
              </Button>
            </>
          }
          onClose={() => setSigningOut(false)}
          title="Sign out?"
        />
      ) : null}
    </>
  )
}

/**
 * A settings group. On a phone: a small label over a grouped list, like the
 * mobile app. On wider screens: the dashboard's card, its title in a header row.
 */
function Section({ children, hint, title }: { children: ReactNode; hint?: string; title: string }) {
  return (
    <section className="md:bg-card md:border-border md:overflow-hidden md:rounded-xl md:border">
      <h2 className="text-muted-foreground md:text-foreground md:border-border mb-2 px-1 text-xs font-semibold tracking-wider uppercase md:mb-0 md:border-b md:px-5 md:py-3.5 md:text-base md:tracking-normal md:normal-case">
        {title}
      </h2>
      <div className="bg-card border-border divide-border divide-y overflow-hidden rounded-xl border md:rounded-none md:border-0 md:px-1.5">
        {children}
      </div>
      {hint ? (
        <p className="text-muted-foreground md:border-border mt-2 px-1 text-xs leading-relaxed md:mt-0 md:border-t md:px-5 md:py-3">
          {hint}
        </p>
      ) : null}
    </section>
  )
}

function RowContent({
  badge,
  icon: Icon,
  subtitle,
  title,
  trailing,
}: {
  badge?: number
  icon: typeof Bell
  subtitle?: string
  title: string
  trailing?: ReactNode
}) {
  return (
    <>
      <span className="bg-secondary text-lavender flex size-9 shrink-0 items-center justify-center rounded-lg">
        <Icon className="size-[18px]" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="block text-sm font-medium">{title}</span>
        {subtitle ? (
          <span className="text-muted-foreground block truncate text-xs">{subtitle}</span>
        ) : null}
      </span>
      {badge ? (
        <span className="bg-lavender text-navy rounded-full px-2 py-0.5 text-xs font-semibold tabular-nums">
          {badge}
        </span>
      ) : null}
      {trailing ?? <ChevronRight className="text-muted-foreground size-4 shrink-0" />}
    </>
  )
}

function RowLink(
  props: Parameters<typeof RowContent>[0] & {
    search?: Record<string, never>
    to: '/approvals' | '/notifications' | '/retake-face'
  },
) {
  return (
    <Link
      className="hover:bg-accent active:bg-accent flex items-center gap-3 px-3.5 py-3 transition-colors"
      search={props.search}
      to={props.to}
    >
      <RowContent {...props} />
    </Link>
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
    <div className="flex items-center gap-3 px-3.5 py-3">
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
            <Button className="h-8 px-2.5 text-xs" onClick={() => setConfirm(true)} variant="ghost">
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
                variant="outline"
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
      className="hover:bg-accent active:bg-accent flex w-full items-center gap-3 px-3.5 py-3 text-left transition-colors disabled:opacity-60"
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

function EditNameDialog({ name, onClose }: { name: string; onClose: () => void }) {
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
    <Dialog
      footer={
        <>
          <Button disabled={save.isPending} onClick={onClose} variant="outline">
            Cancel
          </Button>
          <Button loading={save.isPending} onClick={submit}>
            Save
          </Button>
        </>
      }
      onClose={() => !save.isPending && onClose()}
      title="Your name"
    >
      <form
        noValidate
        onSubmit={(e) => {
          e.preventDefault()
          submit()
        }}
      >
        <FieldLabel htmlFor="display-name">Name</FieldLabel>
        <TextInput
          autoComplete="name"
          error={error}
          id="display-name"
          maxLength={100}
          onChange={(e) => setValue(e.target.value)}
          placeholder="Your name"
          value={value}
        />
        {save.isError ? <ErrorAlert className="mt-3">{save.error.message}</ErrorAlert> : null}
      </form>
    </Dialog>
  )
}
