// The API may run on a host that sleeps when idle and needs about a minute to
// wake, so a slow or failed first load is not necessarily an outage.

export const SLOW_LOAD_MS = 5000;
export const WAKING_TEXT = 'The service is waking up. This can take about a minute.';

/** Call `onSlow` once after `delay` ms. Returns a cleanup function. */
export function startSlowTimer(onSlow, { delay = SLOW_LOAD_MS, clock = globalThis } = {}) {
  const timer = clock.setTimeout(onSlow, delay);
  return () => clock.clearTimeout(timer);
}

/**
 * True when a failure could come from a sleeping host: no usable response, or a
 * bare gateway error. A 502/503/504 with a `detail` was written by the API
 * itself (e.g. "not configured"), so the service is awake.
 */
export function mayBeWaking(err) {
  return err?.kind === 'network' || (err?.kind === 'upstream' && !err.detail);
}

/** Error copy when nothing has loaded yet; other errors use `describe`. */
export function describeFirstLoadError(err, describe) {
  if (!mayBeWaking(err)) return describe(err);
  if (err.kind === 'network') {
    return {
      title: 'Can’t reach the prediction service',
      message:
        'It may be waking up, which can take about a minute. Wait a moment, then try again. If it keeps failing, check your connection and that the API is running.',
    };
  }
  return {
    title: 'The service isn’t ready yet',
    message:
      'It may be waking up, which can take about a minute. Wait a moment, then try again.',
  };
}
