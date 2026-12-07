import { useEffect, useRef, useState } from 'react';
import { Easing, LinearTransition } from 'react-native-reanimated';
import type { components } from '../api/schema';
import type { Read } from '../data/useRead';
import type { WsEvent } from '../realtime/useGameEvents';
import type { Replay } from './BuildingDrawing';
import { standingsOrder } from './facade';

type Standings = components['schemas']['BuildingStandings'];

// Rows move to their new order after a flip instead of jumping (DESIGN.md section 11).
export const REORDER = LinearTransition.duration(200).easing(
  Easing.bezier(0.77, 0, 0.175, 1),
);

// A flip here: keep what the building looked like, read the standings again, then replay the
// change floor by floor once the new standings arrive (DESIGN.md section 11). The caller passes
// onEvent to its one useGameEvents.
export function useFlipReplay(id: number, standings: Read<Standings>) {
  const data = standings.data;
  const owner = data?.owner?.code ?? null;
  const teams = data ? standingsOrder(data.teams, owner) : [];
  const refetch = standings.refresh;
  const flipFrom = useRef<{ teams: typeof teams; owner: string | null }>(null);
  const [replay, setReplay] = useState<Replay | null>(null);
  const onEvent = (e: WsEvent) => {
    if (e.type === 'building_flipped' && e.building_id === id) {
      flipFrom.current = { teams, owner };
      refetch();
    }
  };
  useEffect(() => {
    if (flipFrom.current && data) {
      const from = flipFrom.current;
      flipFrom.current = null;
      setReplay({
        kind: 'flip',
        from: from.teams,
        owner: from.owner,
        key: Date.now(),
      });
    }
  }, [data]);
  return { data, teams, owner, replay, onEvent };
}
