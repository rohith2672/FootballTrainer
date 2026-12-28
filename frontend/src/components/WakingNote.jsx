import { useEffect, useState } from 'react';
import { WAKING_TEXT, startSlowTimer } from '../lib/waking.js';

/**
 * Explains a slow first load. Render it inside a role="status" element, and
 * only while nothing has loaded yet: unmounting clears the timer.
 */
export default function WakingNote() {
  const [slow, setSlow] = useState(false);
  useEffect(() => startSlowTimer(() => setSlow(true)), []);
  return slow ? <p className="waking-note">{WAKING_TEXT}</p> : null;
}
