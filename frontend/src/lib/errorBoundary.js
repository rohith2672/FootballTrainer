/**
 * Whether an error boundary should clear its error after an update. Only an
 * error that was already on screen is cleared: when the new route itself
 * crashes, the key changes in the same update and resetting would loop.
 */
export function shouldResetBoundary(prevProps, prevState, props, state) {
  return Boolean(prevState.failed && state.failed) && prevProps.resetKey !== props.resetKey;
}
