import mark1 from '../../assets/figma/mascot/mark-1.svg'
import mark2 from '../../assets/figma/mascot/mark-2.svg'
import { Mascot } from '../../components/brand/Mascot'
import { PendingApprovalsBanner } from '../approvals/PendingApprovalsBanner'
import { NotificationBell } from '../notifications/NotificationBell'
import { NewPhotosBanner } from '../photos/NewPhotosBanner'
import { JoinEventCard } from './JoinEventCard'

/**
 * Figma ui / home page: "MultiAi" and the bell on top, a large excited mascot,
 * and the Join Event card overlapping its lower half. The joined events live on
 * the Events tab.
 *
 * Desktop: the same column, centred, on the page's lavender gradient.
 */
export function HomePage() {
  return (
    <div className="from-secondary to-muted min-h-[calc(100dvh-6.5rem)] bg-gradient-to-b px-6 pb-8 md:min-h-full md:rounded-2xl">
      <header className="flex items-center justify-between pt-6 md:hidden">
        <p className="text-foreground text-2xl leading-5 font-semibold">MultiAi</p>
        <NotificationBell />
      </header>

      <div className="mx-auto max-w-[375px] md:max-w-[420px] md:pt-10">
        <PendingApprovalsBanner />
        <NewPhotosBanner />

        <div className="relative mx-auto mt-6 h-[138px] w-[201px]">
          <Mascot className="absolute top-0 left-0 h-[205px] w-[201px]" />
          {/* The two "excited" marks next to the mascot's head (Figma 36:4683, 36:4684). */}
          <img
            alt=""
            className="mascot-mark absolute -top-2 left-[calc(50%+81px)] h-[25.4px] w-[16.9px] rotate-[-8deg]"
            src={mark1}
          />
          <img
            alt=""
            className="mascot-mark absolute top-[9px] left-[calc(50%+99px)] h-[25.4px] w-[17.7px] rotate-[35.6deg] [animation-delay:120ms]"
            src={mark2}
          />
        </div>

        <JoinEventCard />
      </div>
    </div>
  )
}
