// /upcoming answers 200 with "X-Partial-Failure: PD,SA" when some leagues could
// not be fetched. These helpers turn that header into copy for the dashboard.
import { LEAGUES, leagueInfo } from './matches.js';

/** Known league codes in the header, in display order. Anything else is ignored. */
export function parsePartialFailure(header) {
  if (typeof header !== 'string') return [];
  const listed = new Set(header.split(',').map((code) => code.trim().toUpperCase()));
  return Object.keys(LEAGUES).filter((code) => listed.has(code));
}

function joinNames(names) {
  if (names.length < 2) return names[0] ?? '';
  return `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]}`;
}

/**
 * Notice `{ title, message }` for leagues missing from the page, or null.
 * `requested`: the league the user chose (if any), named first when it failed.
 * `active`: the single league being shown, or null for a view across leagues.
 * `empty`: the leagues that did load returned no fixtures at all.
 */
export function partialFailureNotice(failed, { requested = null, active = null, empty = false } = {}) {
  if (!failed?.length) return null;
  const requestedFailed = failed.includes(requested);
  const codes = requestedFailed ? [requested, ...failed.filter((code) => code !== requested)] : failed;
  const title = `Couldn’t load ${joinNames(codes.map((code) => leagueInfo(code).name))} fixtures`;

  let message = 'They are missing from this page for now.';
  if (empty) message = 'The other leagues have no upcoming fixtures.';
  else if (active && requestedFailed) message = `Showing ${leagueInfo(active).name} instead.`;
  else if (active) message = `${leagueInfo(active).name} fixtures loaded normally.`;
  return { title, message };
}
