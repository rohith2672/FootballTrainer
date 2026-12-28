import test from 'node:test';
import assert from 'node:assert/strict';
import { ApiError, describeError, describeTeamError, describeTrackRecordError, fetchUpcoming } from '../src/api.js';
import { shouldResetBoundary } from '../src/lib/errorBoundary.js';
import { parsePartialFailure, partialFailureNotice } from '../src/lib/partialFailure.js';
import { SLOW_LOAD_MS, describeFirstLoadError, startSlowTimer } from '../src/lib/waking.js';

// ---- Partial failures ----------------------------------------------------------

test('parsePartialFailure keeps known codes only, once, in display order', () => {
  assert.deepEqual(parsePartialFailure('SA,PL'), ['PL', 'SA']);
  assert.deepEqual(parsePartialFailure(' pl , PL,,XX, constructor,__proto__,<b>'), ['PL']);
  for (const value of [null, undefined, '', ' , ', 42]) assert.deepEqual(parsePartialFailure(value), []);
});

test('fetchUpcoming returns the matches and the leagues that failed', async (t) => {
  const reply = (body, headers) => async () => new Response(JSON.stringify(body), { headers });
  const mock = t.mock.method(globalThis, 'fetch', reply([{ league: 'PD' }], { 'X-Partial-Failure': 'PL,SA' }));
  assert.deepEqual(await fetchUpcoming(), { matches: [{ league: 'PD' }], failedLeagues: ['PL', 'SA'] });
  mock.mock.mockImplementation(reply([], { 'X-Partial-Failure': 'CL' }));
  assert.deepEqual(await fetchUpcoming(), { matches: [], failedLeagues: ['CL'] });
  mock.mock.mockImplementation(reply([]));
  assert.deepEqual(await fetchUpcoming(), { matches: [], failedLeagues: [] });
});

test('the notice names missing leagues and follows the league filter', () => {
  assert.equal(partialFailureNotice([]), null);
  const all = partialFailureNotice(['PL', 'PD', 'SA']);
  assert.equal(all.title, 'Couldn’t load Premier League, La Liga and Serie A fixtures');
  assert.match(all.message, /missing from this page/);

  const replaced = partialFailureNotice(['PL', 'SA'], { requested: 'SA', active: 'PD' });
  assert.equal(replaced.title, 'Couldn’t load Serie A and Premier League fixtures');
  assert.equal(replaced.message, 'Showing La Liga instead.');

  assert.equal(
    partialFailureNotice(['PL'], { requested: 'PD', active: 'PD' }).message,
    'La Liga fixtures loaded normally.',
  );
  assert.match(partialFailureNotice(['PL'], { empty: true }).message, /no upcoming fixtures/);
});

// ---- Waking service --------------------------------------------------------------

test('first-load network and bare gateway errors mention a waking service', () => {
  for (const describe of [describeError, describeTeamError, describeTrackRecordError]) {
    for (const err of [
      new ApiError('network', 'x'),
      ...[502, 503, 504].map((status) => new ApiError('upstream', 'x', status)),
    ]) {
      assert.match(describeFirstLoadError(err, describe).message, /waking up.*about a minute/);
    }
  }
});

test('first-load errors answered by the API keep their own copy', () => {
  const missingKey = new ApiError('upstream', 'x', 503, 'Fixture source not configured (FOOTBALL_DATA_API_KEY missing)');
  assert.equal(describeFirstLoadError(missingKey, describeError).title, 'Data source not configured');
  for (const err of [
    missingKey,
    new ApiError('upstream', 'x', 503, 'DATABASE_URL is not configured'),
    new ApiError('upstream', 'x', 503, 'Database unavailable'),
    new ApiError('server', 'x', 500),
    new ApiError('client', 'x', 404, 'Not Found'),
  ]) {
    assert.deepEqual(describeFirstLoadError(err, describeError), describeError(err));
  }
});

test('the slow timer fires once after the delay and can be cancelled', (t) => {
  t.mock.timers.enable({ apis: ['setTimeout'] });
  let calls = 0;
  startSlowTimer(() => { calls += 1; });
  t.mock.timers.tick(SLOW_LOAD_MS - 1);
  assert.equal(calls, 0);
  t.mock.timers.tick(1);
  assert.equal(calls, 1);

  const cancel = startSlowTimer(() => { calls += 1; });
  cancel();
  t.mock.timers.tick(SLOW_LOAD_MS * 2);
  assert.equal(calls, 1);
});

// ---- Error boundary ----------------------------------------------------------------

test('the boundary resets on navigation, but not for a crash on the new route', () => {
  const [a, b] = [{ resetKey: 'a' }, { resetKey: 'b' }];
  const [ok, failed] = [{ failed: false }, { failed: true }];
  assert.equal(shouldResetBoundary(a, failed, b, failed), true);
  assert.equal(shouldResetBoundary(a, failed, a, failed), false);
  assert.equal(shouldResetBoundary(a, ok, b, failed), false);
  assert.equal(shouldResetBoundary(a, ok, b, ok), false);
});
