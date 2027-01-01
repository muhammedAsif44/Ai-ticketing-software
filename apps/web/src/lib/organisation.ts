import type { Option } from '@/lib/api/gen'

/** Select value for "no choice": a select item cannot have an empty value. */
export const NONE = 'none'

/**
 * Items for a department, location or team drop-down. `current` keeps a
 * deactivated choice visible on a record that already has it.
 */
export function optionItems(options: Option[] = [], noneLabel: string, current?: Option | null) {
  const all = current && !options.some((o) => o.id === current.id) ? [...options, current] : options
  return { [NONE]: noneLabel, ...Object.fromEntries(all.map((o) => [o.id, o.name])) }
}

export function idOrNull(value: string): string | null {
  return value === NONE || value === '' ? null : value
}

/** Queries to load again after departments, locations, teams or members change. */
export const ORGANISATION_QUERIES = [
  'listDepartments',
  'listLocations',
  'listTeams',
  'getTeam',
  'getOrganisationOptions',
] as const
