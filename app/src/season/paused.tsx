import { useSyncExternalStore } from 'react';
import { useMe } from '../data/myTeam';
import { useGameEvents } from '../realtime/useGameEvents';
import { Notice } from '../ui/parts';

export const PAUSED_TEXT =
  "The season is paused. Climbs made now don't count until it resumes.";

// One in-memory paused state for every screen. The last season_state event wins; until one
// arrives, Season.paused from GET /seasons/active decides (absent means not paused). The server
// sends the current state first on every connect, so a stale value cannot outlive a reconnect.
let fromEvent: boolean | null = null;
const listeners = new Set<() => void>();

function setFromEvent(paused: boolean) {
  if (fromEvent !== paused) {
    fromEvent = paused;
    listeners.forEach(l => l());
  }
}

export function resetPausedState() {
  fromEvent = null;
  listeners.forEach(l => l());
}

export function usePaused(): boolean {
  const live = useSyncExternalStore(
    cb => {
      listeners.add(cb);
      return () => listeners.delete(cb);
    },
    () => fromEvent,
  );
  const season = useMe().data?.season;
  return live ?? season?.paused ?? false;
}

// Mounted once, next to the flip banner, so there is one subscription to the event stream.
export function SeasonStateListener() {
  useGameEvents(e => {
    if (e.type === 'season_state') {
      setFromEvent(e.paused);
    }
  });
  return null;
}

// At the top of Climb, Buildings, Building and Ranks. Nothing else is disabled.
export function PausedNotice() {
  return usePaused() ? <Notice message={PAUSED_TEXT} /> : null;
}
