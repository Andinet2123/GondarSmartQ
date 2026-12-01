import type { ProviderScheduleResponse } from '../types/api'

export const WEEKDAYS = [
  'Monday',
  'Tuesday',
  'Wednesday',
  'Thursday',
  'Friday',
  'Saturday',
  'Sunday',
] as const

export function getWeekdayName(dayOfWeek: number): string {
  return WEEKDAYS[dayOfWeek] ?? `Day ${dayOfWeek}`
}

export function normalizeTimeToHms(timeValue: string): string {
  const cleaned = timeValue.trim()
  if (/^\d{2}:\d{2}$/.test(cleaned)) {
    return `${cleaned}:00`
  }
  return cleaned
}

export function formatTimeHm(timeValue: string): string {
  return timeValue.slice(0, 5)
}

export function findOverlappingSchedule(
  existing: ProviderScheduleResponse[],
  candidate: { day_of_week: number; start_time: string; end_time: string },
  excludeScheduleId?: string,
): ProviderScheduleResponse | null {
  const candStart = normalizeTimeToHms(candidate.start_time)
  const candEnd = normalizeTimeToHms(candidate.end_time)

  for (const item of existing) {
    if (!item.is_active) continue
    if (excludeScheduleId && item.id === excludeScheduleId) continue
    if (item.day_of_week !== candidate.day_of_week) continue

    const itemStart = normalizeTimeToHms(item.start_time)
    const itemEnd = normalizeTimeToHms(item.end_time)
    if (itemStart < candEnd && itemEnd > candStart) {
      return item
    }
  }

  return null
}
