import { Link } from '@tanstack/react-router'
import { Calendar, Check, Copy, Download, Images, QrCode, Upload } from 'lucide-react'
import { useState } from 'react'
import QRCode from 'react-qr-code'

import {
	Button,
	Card,
	CardContent,
	CardFooter,
	CardHeader,
	CardTitle,
	Dialog,
	DialogContent,
	DialogDescription,
	DialogHeader,
	DialogTitle,
} from '@/shared/ui'

import type { MultiEvent } from '../types'

import { EventStatusBadge } from './event-status-badge'

const formatDateTime = (value: string) =>
	new Date(value).toLocaleString(undefined, {
		year: 'numeric',
		month: 'short',
		day: '2-digit',
		hour: '2-digit',
		minute: '2-digit',
	})

interface EventCardProps {
	event: MultiEvent
}

export function EventCard({ event }: EventCardProps) {
	const [isQrOpen, setIsQrOpen] = useState(false)
	const [isExporting, setIsExporting] = useState(false)
	const [isCopied, setIsCopied] = useState(false)
	const [exportError, setExportError] = useState<string | null>(null)

	const handleCopyCode = async () => {
		try {
			if (navigator.clipboard?.writeText) {
				await navigator.clipboard.writeText(event.eventCode)
			} else {
				const textarea = document.createElement('textarea')
				textarea.value = event.eventCode
				textarea.style.position = 'fixed'
				textarea.style.opacity = '0'
				document.body.appendChild(textarea)
				textarea.select()
				document.execCommand('copy')
				document.body.removeChild(textarea)
			}
			setIsCopied(true)
			setTimeout(() => setIsCopied(false), 1500)
		} catch {
			// clipboard access denied by the browser; nothing more we can do here
		}
	}

	const handleExportPdf = async () => {
		setIsExporting(true)
		setExportError(null)
		try {
			const { exportEventPdf } = await import('../utils/export-event-pdf')
			await exportEventPdf(event)
		} catch (error) {
			// The PDF chunk may fail to load (offline, stale deploy).
			console.error('Failed to export event PDF', error)
			setExportError('Could not generate the PDF. Please try again.')
		} finally {
			setIsExporting(false)
		}
	}

	return (
		<Card className="border-border bg-card gap-0 rounded-2xl border py-0 shadow-[0_1px_0_rgba(0,1,44,0.04),0_24px_48px_-28px_rgba(0,1,44,0.28)] transition-shadow hover:shadow-[0_1px_0_rgba(0,1,44,0.04),0_28px_56px_-24px_rgba(0,1,44,0.38)]">
			<CardHeader className="flex flex-row items-start justify-between gap-2 p-5 pb-3">
				<CardTitle className="text-lg leading-snug font-semibold tracking-[-0.02em]">
					{event.name}
				</CardTitle>
				<EventStatusBadge status={event.status} />
			</CardHeader>
			<CardContent className="space-y-4 px-5 pb-5">
				<div className="text-muted-foreground flex items-center gap-2 text-sm">
					<Calendar className="size-4" />
					<span>
						{formatDateTime(event.eventDate)}
						{event.endDate ? ` to ${formatDateTime(event.endDate)}` : ''}
					</span>
				</div>
				<div className="bg-muted/60 flex items-center justify-between gap-2 rounded-xl px-3 py-2">
					<span className="font-mono text-sm tracking-wider">{event.eventCode}</span>
					<div className="flex items-center gap-1">
						<Button
							variant="ghost"
							size="icon-sm"
							type="button"
							onClick={() => setIsQrOpen(true)}
							aria-label="Show QR code"
						>
							<QrCode className="size-4" />
						</Button>
						<Button
							variant="ghost"
							size="icon-sm"
							type="button"
							onClick={() => void handleCopyCode()}
							aria-label="Copy event code"
						>
							{isCopied ? (
								<Check className="size-4 text-green-600" />
							) : (
								<Copy className="size-4" />
							)}
						</Button>
					</div>
				</div>
				<div className="grid grid-cols-2 gap-2">
					<Button
						variant="outline"
						render={<Link to="/multi/events/$eventId" params={{ eventId: event.id }} />}
					>
						<Images className="mr-2 size-4" />
						Photos
					</Button>
					<Button render={<Link to="/multi/upload" search={{ event: event.id }} />}>
						<Upload className="mr-2 size-4" />
						Upload
					</Button>
				</div>
			</CardContent>

			<Dialog open={isQrOpen} onOpenChange={setIsQrOpen}>
				<DialogContent className="sm:max-w-xs">
					<DialogHeader>
						<DialogTitle>{event.name}</DialogTitle>
						<DialogDescription>
							Scan to get the join code for this event.
						</DialogDescription>
					</DialogHeader>
					<div className="flex flex-col items-center gap-4 py-2">
						<div className="rounded-md bg-white p-4">
							<QRCode value={event.eventCode} size={192} />
						</div>
						<span className="font-mono text-sm">{event.eventCode}</span>
					</div>
					<CardFooter className="justify-center px-0">
						<Button
							type="button"
							variant="outline"
							disabled={isExporting}
							onClick={() => void handleExportPdf()}
						>
							<Download className="size-4" />
							{isExporting ? 'Exporting...' : 'Export as PDF'}
						</Button>
					</CardFooter>
					{exportError && (
						<p className="text-destructive text-center text-sm" role="alert">
							{exportError}
						</p>
					)}
				</DialogContent>
			</Dialog>
		</Card>
	)
}
