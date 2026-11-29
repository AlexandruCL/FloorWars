import { useState } from 'react';
import {
  ScrollView,
  StyleSheet,
  useWindowDimensions,
  View,
} from 'react-native';
import { api } from '../api/client';
import type { components } from '../api/schema';
import { pullToRefresh, ReadState, useRead } from '../data/useRead';
import type { ActiveCheckin } from '../native/NativeFloorSensors';
import { BuildingRow, useBuildingList } from '../screens/BuildingsScreen';
import { BuildingDrawing } from '../standings/BuildingDrawing';
import { standingsOrder } from '../standings/facade';
import { Body, Button, ErrorText, Sheet } from '../ui/parts';
import { setActiveCheckin } from './active';
import {
  atTime,
  errorKind,
  failureText,
  SWITCH_LOCK_MS,
  unlockFor,
  type Checkin,
} from './state';

type Building = components['schemas']['Building'];

// Remote check-in (DESIGN.md section 10): the pick sheet lists the buildings, tapping one opens
// the confirm sheet. One Modal whose content changes, so two sheets never animate at once.
// `building` skips the list (Building's "Check in here").
export function PickCheckin({
  visible,
  building,
  here,
  onClose,
  onDone,
}: {
  visible: boolean;
  building?: Building;
  here: ActiveCheckin | null;
  onClose: () => void;
  onDone: (checkin: Checkin) => void;
}) {
  const [picked, setPicked] = useState<Building | null>(null);
  // Set when the picked building left the game: back on the list, which reads it again.
  const [gone, setGone] = useState<string | null>(null);
  const chosen = building ?? picked;
  const close = () => {
    setPicked(null);
    setGone(null);
    onClose();
  };
  return (
    <Sheet
      visible={visible}
      title={chosen ? `Check in to ${chosen.name}?` : 'Pick a building'}
      onClose={close}
    >
      {!visible ? null : chosen ? (
        <Confirm
          key={chosen.id}
          building={chosen}
          here={here}
          onCancel={close}
          onDone={c => {
            setPicked(null);
            onDone(c);
          }}
          // Building's sheet has no list to go back to; it shows the message itself.
          onGone={
            building
              ? undefined
              : message => {
                  setGone(message);
                  setPicked(null);
                }
          }
        />
      ) : (
        <PickList
          here={here}
          notice={gone}
          onPick={b => {
            setGone(null);
            setPicked(b);
          }}
        />
      )}
    </Sheet>
  );
}

// Mounting reads GET /buildings again (useRead), so a list shown after a refused pick is fresh.
function PickList({
  here,
  notice,
  onPick,
}: {
  here: ActiveCheckin | null;
  notice: string | null;
  onPick: (b: Building) => void;
}) {
  const { height } = useWindowDimensions();
  const { buildings, standings, list } = useBuildingList(here?.building_id);
  return (
    <ScrollView
      style={{ maxHeight: height * 0.6 }}
      refreshControl={pullToRefresh(buildings)}
    >
      <ErrorText message={notice} />
      <ReadState read={buildings} />
      {buildings.data && list.length === 0 && (
        <Body>No buildings are set up for this season yet.</Body>
      )}
      {list.map(b => (
        <BuildingRow
          key={b.id}
          building={b}
          standings={standings.data?.get(b.id)}
          loaded={!!standings.data}
          isHere={b.id === here?.building_id}
          onPress={() => onPick(b)}
        />
      ))}
    </ScrollView>
  );
}

function Confirm({
  building,
  here,
  onCancel,
  onDone,
  onGone,
}: {
  building: Building;
  here: ActiveCheckin | null;
  onCancel: () => void;
  onDone: (checkin: Checkin) => void;
  onGone?: (message: string) => void;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const id = building.id;
  const standings = useRead(`standings:${id}`, () =>
    api('get', '/buildings/{id}/standings', { path: { id } }),
  );
  const owner = standings.data?.owner?.code ?? null;
  const teams = standings.data
    ? standingsOrder(standings.data.teams, owner)
    : [];
  const now = Date.now();
  const renew = here?.building_id === id;
  // A renewal keeps the lock it has; a switch (or a first check-in) starts one now.
  const lockUntil =
    renew && here ? here.switch_locked_until_ms : now + SWITCH_LOCK_MS;
  const text = `Your climbs count here for 24 hours.${
    lockUntil > now
      ? ` You can't switch to another building until ${atTime(lockUntil, now)}.`
      : ''
  }`;

  const submit = async () => {
    setBusy(true);
    setError(null);
    try {
      const checkin: Checkin = await api('post', '/checkins', {
        body: { method: 'pick', building_id: id },
      });
      await setActiveCheckin(checkin, building.name);
      onDone(checkin);
    } catch (e) {
      const kind = errorKind(e, 'pick');
      const message = failureText(
        kind,
        unlockFor(e, here?.switch_locked_until_ms),
      );
      if (kind === 'gone' && onGone) {
        return onGone(message);
      }
      setError(message);
      setBusy(false);
    }
  };

  return (
    <>
      <View style={styles.confirm}>
        <BuildingDrawing
          buildingId={id}
          teams={teams}
          owner={owner}
          width={48}
          height={64}
        />
        <View style={styles.grow}>
          <Body>{text}</Body>
        </View>
      </View>
      <ErrorText message={error} />
      <View style={styles.actions}>
        <Button
          title={renew ? 'Renew for 24 hours' : 'Check in here'}
          busy={busy}
          onPress={submit}
        />
        <Button title="Cancel" variant="text" onPress={onCancel} />
      </View>
    </>
  );
}

const styles = StyleSheet.create({
  confirm: { flexDirection: 'row', alignItems: 'flex-start', gap: 14 },
  grow: { flex: 1 },
  actions: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    alignItems: 'center',
    gap: 8,
  },
});
