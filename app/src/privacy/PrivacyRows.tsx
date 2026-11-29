import { useState } from 'react';
import { actionFailureMessage, MESSAGES } from '../data/useRead';
import { Body, Button, ErrorText, Row, Sheet } from '../ui/parts';
import { deleteMyAccount, exportMyData, ShareFailed } from './account';

// Export my data (GDPR export). A failure shows under the row in the shared wording.
export function ExportRow() {
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string | undefined>();
  return (
    <Row
      title="Export my data"
      subline={failure}
      onPress={async () => {
        if (busy) {
          return;
        }
        setBusy(true);
        setFailure(undefined);
        try {
          await exportMyData();
        } catch (e) {
          setFailure(
            e instanceof ShareFailed
              ? MESSAGES.errorAction
              : actionFailureMessage(e, MESSAGES.exportLimit),
          );
        } finally {
          setBusy(false);
        }
      }}
    />
  );
}

// Delete my account: a confirm sheet, no typing. The sheet stays open on failure.
export function DeleteRow() {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);
  const close = () => {
    if (!busy) {
      setOpen(false);
      setFailure(null);
    }
  };
  const confirm = async () => {
    setBusy(true);
    setFailure(null);
    try {
      await deleteMyAccount();
    } catch (e) {
      setFailure(actionFailureMessage(e));
      setBusy(false);
    }
  };
  return (
    <>
      <Row title="Delete my account" danger onPress={() => setOpen(true)} />
      <Sheet visible={open} title="Delete your account?" onClose={close}>
        <Body>
          Your climbs, points and team membership are removed for good. Climbs
          not uploaded yet are lost.
        </Body>
        <ErrorText message={failure} />
        <Button
          title="Delete account"
          variant="danger"
          busy={busy}
          onPress={confirm}
        />
        <Button title="Cancel" variant="text" disabled={busy} onPress={close} />
      </Sheet>
    </>
  );
}
