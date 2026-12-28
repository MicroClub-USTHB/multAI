import { useQuery } from '@tanstack/react-query'
import { Link } from '@tanstack/react-router'
import { clsx } from 'clsx'
import { ChevronUp, ListFilter, Search, X } from 'lucide-react'
import { type FormEvent, useEffect, useMemo, useState } from 'react'

import { EmptyState } from '../../components/EmptyState'
import { Sheet } from '../../components/Sheet'
import {
  Button,
  CtaButton,
  Pagination,
  QueryError,
  RoundIconButton,
  SegmentedTabs,
  Skeleton,
} from '../../components/ui'
import { type MemberEvent, myEventsQuery } from './api'
import { EventFolder } from './EventCards'

type Tab = 'active' | 'all' | 'archived'
type Sort = 'a-z' | 'newest' | 'oldest' | 'random' | 'z-a'

const GRID =
  'grid grid-cols-2 gap-x-[30px] gap-y-[15px] sm:grid-cols-3 md:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5'
/** Figma shows 3 rows of 2 per page on a phone; wide screens get more per page. */
const PER_PAGE = { desktop: 15, phone: 6 }

/**
 * Figma ui / event page: "Events" with search and sort buttons, the count,
 * tabs, a grid of folders and pagination. Search opens the Figma search
 * screen; sort opens the "Sort by" sheet. The Figma tabs are All / Internal /
 * External; events have no type yet (issue #143), so the tabs split by status.
 */
export function EventsPage() {
  const events = useQuery(myEventsQuery())
  const [tab, setTab] = useState<Tab>('all')
  const [sort, setSort] = useState<Sort>('newest')
  const [query, setQuery] = useState('')
  const [searching, setSearching] = useState(false)
  const [sorting, setSorting] = useState(false)
  const [page, setPage] = useState(1)
  const perPage = useMediaQuery('(min-width: 768px)') ? PER_PAGE.desktop : PER_PAGE.phone

  const all = useMemo(() => events.data ?? [], [events.data])
  const counts = {
    active: all.filter((e) => e.status !== 'archived').length,
    all: all.length,
    archived: all.filter((e) => e.status === 'archived').length,
  }
  const shown = useMemo(() => {
    const needle = query.trim().toLowerCase()
    const list = all
      .filter((e) => tab === 'all' || (tab === 'archived') === (e.status === 'archived'))
      .filter((e) => !needle || e.name.toLowerCase().includes(needle))
    return sortEvents(list, sort)
  }, [all, query, sort, tab])
  const pages = Math.max(1, Math.ceil(shown.length / perPage))
  const current = Math.min(page, pages)
  const pageItems = shown.slice((current - 1) * perPage, current * perPage)

  return (
    <div className="px-6 pt-6 pb-4 md:px-8">
      <header className="mb-5 space-y-2">
        <div className="flex items-start justify-between gap-3">
          <h1 className="text-primary text-3xl font-bold">Events</h1>
          <div className="flex gap-[7px]">
            <RoundIconButton
              active={Boolean(query)}
              icon={Search}
              label="Search events"
              onClick={() => setSearching(true)}
            />
            <RoundIconButton
              icon={ListFilter}
              label="Sort events"
              onClick={() => setSorting(true)}
            />
          </div>
        </div>
        <p className="text-muted-foreground text-sm">
          {events.data ? `${all.length} event${all.length === 1 ? '' : 's'} joined` : ' '}
        </p>
      </header>

      {query ? (
        <div className="mb-4 flex items-center gap-2 text-sm">
          <span className="text-muted-foreground">Results for</span>
          <span className="bg-secondary text-foreground inline-flex items-center gap-1 rounded-full py-1 pr-1 pl-3 font-medium">
            {query}
            <button
              aria-label="Clear search"
              className="hover:bg-ring rounded-full p-0.5"
              onClick={() => setQuery('')}
              type="button"
            >
              <X className="size-3.5" />
            </button>
          </span>
        </div>
      ) : null}

      <div className="mb-5 md:max-w-md">
        <SegmentedTabs
          onChange={(value) => {
            setTab(value)
            setPage(1)
          }}
          options={[
            { label: `All (${counts.all})`, value: 'all' },
            { label: `Active (${counts.active})`, value: 'active' },
            { label: `Archived (${counts.archived})`, value: 'archived' },
          ]}
          value={tab}
        />
      </div>

      {events.isPending ? (
        <div className={GRID}>
          {Array.from({ length: 6 }, (_, i) => (
            <div className="flex flex-col items-center gap-3" key={i}>
              <Skeleton className="h-[138px] w-[145px]" />
              <Skeleton className="h-5 w-24" />
            </div>
          ))}
        </div>
      ) : events.isError ? (
        <QueryError message={events.error.message} onRetry={() => void events.refetch()} />
      ) : pageItems.length === 0 ? (
        <EmptyState
          action={
            all.length ? (
              <Button onClick={() => setQuery('')}>Clear search</Button>
            ) : (
              <Link to="/">
                <Button tabIndex={-1}>Join an event</Button>
              </Link>
            )
          }
          title={all.length ? 'No events match your search' : 'No Events to show here'}
        />
      ) : (
        <>
          <ul className={clsx('stagger', GRID)} key={`${tab}-${sort}-${query}-${current}`}>
            {pageItems.map((event) => (
              <li key={event.id}>
                <EventFolder event={event} />
              </li>
            ))}
          </ul>
          <Pagination onPage={setPage} page={current} pages={pages} />
        </>
      )}

      {searching ? (
        <SearchSheet
          events={all}
          initial={query}
          onClose={() => setSearching(false)}
          onSearch={(value) => {
            setQuery(value)
            setPage(1)
            setSearching(false)
          }}
        />
      ) : null}
      {sorting ? (
        <SortSheet
          onClose={() => setSorting(false)}
          onSave={(value) => {
            setSort(value)
            setPage(1)
            setSorting(false)
          }}
          value={sort}
        />
      ) : null}
    </div>
  )
}

/** Figma search screen: a search field, matching event names, and Search. */
function SearchSheet({
  events,
  initial,
  onClose,
  onSearch,
}: {
  events: MemberEvent[]
  initial: string
  onClose: () => void
  onSearch: (value: string) => void
}) {
  const [value, setValue] = useState(initial)
  const needle = value.trim().toLowerCase()
  const matches = events.filter((e) => !needle || e.name.toLowerCase().includes(needle)).slice(0, 6)
  const submit = (event: FormEvent) => {
    event.preventDefault()
    onSearch(value.trim())
  }
  return (
    <Sheet onClose={onClose} title="Search events">
      <form noValidate onSubmit={submit}>
        <label className="bg-muted border-border focus-within:ring-ring flex items-center gap-2 rounded-lg border px-3.5 focus-within:ring-4">
          <Search aria-hidden className="text-muted-foreground size-4" />
          <input
            aria-label="Search by name"
            autoFocus
            className="text-foreground placeholder:text-muted-foreground h-11 flex-1 bg-transparent text-base outline-none"
            enterKeyHint="search"
            onChange={(e) => setValue(e.target.value)}
            placeholder="Search by name"
            type="search"
            value={value}
          />
        </label>
        <ul className="my-3">
          {matches.map((event) => (
            <li key={event.id}>
              <button
                className="text-foreground hover:bg-muted flex w-full items-center gap-2 rounded-md px-2 py-2.5 text-left text-sm"
                onClick={() => onSearch(event.name)}
                type="button"
              >
                <Search aria-hidden className="text-muted-foreground size-4" />
                {event.name}
              </button>
            </li>
          ))}
        </ul>
        <CtaButton label="Search" type="submit" />
      </form>
    </Sheet>
  )
}

/** Figma "Sort by" sheet: Date (Newest, Oldest), Alphabet (A-Z, Z-A, Random). */
function SortSheet({
  onClose,
  onSave,
  value,
}: {
  onClose: () => void
  onSave: (value: Sort) => void
  value: Sort
}) {
  const [choice, setChoice] = useState<Sort>(value)
  const groups: { options: { label: string; value: Sort }[]; title: string }[] = [
    {
      options: [
        { label: 'Newest', value: 'newest' },
        { label: 'Oldest', value: 'oldest' },
      ],
      title: 'Date',
    },
    {
      options: [
        { label: 'A - Z', value: 'a-z' },
        { label: 'Z - A', value: 'z-a' },
        { label: 'Random', value: 'random' },
      ],
      title: 'Alphabet',
    },
  ]
  return (
    <Sheet
      footer={<CtaButton label="Save changes" onClick={() => onSave(choice)} />}
      onClose={onClose}
      title="Sort by"
    >
      {groups.map((group) => (
        <fieldset className="border-border border-b py-3 last:border-b-0" key={group.title}>
          <legend className="text-foreground flex w-full items-center justify-between text-sm font-medium">
            {group.title}
            <ChevronUp aria-hidden className="text-muted-foreground size-4" />
          </legend>
          <div className="mt-3 space-y-1">
            {group.options.map((option) => (
              <label
                className="text-foreground flex cursor-pointer items-center gap-2.5 rounded-md py-1.5 text-sm"
                key={option.value}
              >
                <input
                  checked={choice === option.value}
                  className="accent-primary size-4"
                  name="sort"
                  onChange={() => setChoice(option.value)}
                  type="radio"
                />
                {option.label}
              </label>
            ))}
          </div>
        </fieldset>
      ))}
    </Sheet>
  )
}

function sortEvents(list: MemberEvent[], sort: Sort): MemberEvent[] {
  const time = (e: MemberEvent) => new Date(e.event_date).getTime()
  const copy = [...list]
  switch (sort) {
    case 'a-z':
      return copy.sort((a, b) => a.name.localeCompare(b.name))
    case 'newest':
      return copy.sort((a, b) => time(b) - time(a))
    case 'oldest':
      return copy.sort((a, b) => time(a) - time(b))
    case 'random':
      return shuffle(copy)
    case 'z-a':
      return copy.sort((a, b) => b.name.localeCompare(a.name))
  }
}

function shuffle<T>(items: T[]): T[] {
  for (let i = items.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1))
    ;[items[i], items[j]] = [items[j], items[i]]
  }
  return items
}

function useMediaQuery(query: string): boolean {
  const [matches, setMatches] = useState(() => window.matchMedia(query).matches)
  useEffect(() => {
    const list = window.matchMedia(query)
    const onChange = () => setMatches(list.matches)
    list.addEventListener('change', onChange)
    return () => list.removeEventListener('change', onChange)
  }, [query])
  return matches
}
