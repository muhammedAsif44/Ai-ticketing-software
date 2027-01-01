import { t } from '@/lib/i18n'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from '@tanstack/react-router'
import { Bell, CheckCheck } from 'lucide-react'
import { toast } from 'sonner'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { Skeleton } from '@/components/ui/skeleton'
import { errorMessage } from '@/lib/api/client'
import type { NotificationOut } from '@/lib/api/gen'
import {
  listNotificationsOptions,
  markAllNotificationsReadMutation,
  markNotificationReadMutation,
} from '@/lib/api/gen/@tanstack/react-query.gen'
import { invalidate } from '@/lib/api/queries'
import { formatDateTime } from '@/lib/tickets'
import { cn } from '@/lib/utils'

/** The bell in the top bar: unread count, latest notifications, mark as read. */
export function NotificationBell() {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const list = useQuery({
    ...listNotificationsOptions({ query: { limit: 20 } }),
    refetchInterval: 30_000, // new replies show up without a reload
  })
  const markOne = useMutation(markNotificationReadMutation())
  const markAll = useMutation(markAllNotificationsReadMutation())
  const unread = list.data?.unread ?? 0

  async function open(item: NotificationOut) {
    try {
      if (!item.read_at) {
        await markOne.mutateAsync({ path: { notification_id: item.id } })
        await invalidate(queryClient, 'listNotifications')
      }
    } catch (error) {
      toast.error(errorMessage(error))
    }
    if (item.ticket_id) await navigate({ to: '/tickets/$ticketId', params: { ticketId: item.ticket_id } })
  }

  async function readAll() {
    try {
      await markAll.mutateAsync({})
      await invalidate(queryClient, 'listNotifications')
    } catch (error) {
      toast.error(errorMessage(error))
    }
  }

  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        render={
          <Button
            variant="ghost"
            size="icon"
            className="relative size-10"
            aria-label={unread > 0 ? t('Notifications, {{unread}} unread', { unread }) : t('Notifications')}
          />
        }
      >
        <Bell className="size-5" aria-hidden />
        {unread > 0 && (
          <span
            aria-hidden
            className="absolute top-1 end-1 grid h-4.5 min-w-4.5 place-items-center rounded-full bg-primary px-1 text-[0.65rem] leading-none font-semibold text-primary-foreground tabular-nums"
          >
            {unread > 99 ? '99+' : unread}
          </span>
        )}
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-[min(22rem,calc(100vw-1.5rem))] p-0">
        <DropdownMenuGroup>
          <div className="flex items-center justify-between gap-2 px-3 py-2">
            <DropdownMenuLabel className="p-0 text-sm font-semibold text-foreground">{t('Notifications')}</DropdownMenuLabel>
            {unread > 0 && (
              <Button
                variant="ghost"
                size="sm"
                className="h-8"
                disabled={markAll.isPending}
                onClick={() => void readAll()}
              >
                <CheckCheck aria-hidden />{t('Mark all read')}</Button>
            )}
          </div>
        </DropdownMenuGroup>
        <DropdownMenuSeparator className="m-0" />
        <div className="max-h-[min(26rem,70dvh)] overflow-y-auto p-1">
          {list.isPending ? (
            <div className="space-y-2 p-2" aria-busy="true" aria-label={t('Loading')}>
              <Skeleton className="h-12 w-full" />
              <Skeleton className="h-12 w-full" />
            </div>
          ) : list.isError ? (
            <p role="alert" className="p-3 text-sm text-destructive">
              {errorMessage(list.error)}
            </p>
          ) : list.data.items.length === 0 ? (
            <p className="p-4 text-center text-sm text-muted-foreground">{t('You are all caught up.')}</p>
          ) : (
            list.data.items.map((item) => (
              <DropdownMenuItem
                key={item.id}
                onClick={() => void open(item)}
                className="items-start gap-2.5 px-2.5 py-2"
              >
                <span
                  aria-hidden
                  className={cn('mt-1.5 size-2 shrink-0 rounded-full', item.read_at ? 'bg-transparent' : 'bg-primary')}
                />
                <span className="min-w-0 flex-1">
                  <span className={cn('block text-sm break-words', !item.read_at && 'font-medium')}>
                    <bdi>{item.title}</bdi>
                    {!item.read_at && <span className="sr-only">{' '}{t('(unread)')}</span>}
                  </span>
                  {item.body && (
                    <span className="line-clamp-2 block text-xs text-muted-foreground break-words"><bdi>{item.body}</bdi></span>
                  )}
                  <time dateTime={item.created_at} className="block text-xs text-muted-foreground">
                    {formatDateTime(item.created_at)}
                  </time>
                </span>
              </DropdownMenuItem>
            ))
          )}
        </div>
      </DropdownMenuContent>
    </DropdownMenu>
  )
}
