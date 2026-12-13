import { useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { describeApiError } from "@/api/errors";
import { Badge, Button, Card, FormAlert } from "@/components/ui";
import { formatDateTime } from "@/utils/date";
import { type InviteInfo, inviteUrl, regenerateInvite, type TripDetail, tripKeys } from "./api";
import { ConfirmAction } from "./ConfirmAction";

export function InviteCard({ trip, invite }: { trip: TripDetail; invite: InviteInfo }) {
  const queryClient = useQueryClient();
  const [feedback, setFeedback] = useState<{ text: string; tone: "error" | "success" } | null>(null);
  const url = inviteUrl(invite.invite_code);
  // Istante di apertura della pagina: basta per dire se il link è già scaduto
  const [openedAt] = useState(() => Date.now());
  const expired = new Date(invite.invite_expires_at).getTime() <= openedAt;

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(url);
      setFeedback({ text: "Link copiato: incollalo nella chat del gruppo.", tone: "success" });
    } catch {
      setFeedback({ text: "Copia non riuscita: seleziona il link e copialo a mano.", tone: "error" });
    }
  };

  const regenerate = async () => {
    setFeedback(null);
    try {
      const fresh = await regenerateInvite(trip.id);
      queryClient.setQueryData<TripDetail>(tripKeys.detail(trip.id), (old) => (old ? { ...old, invite: fresh } : old));
      setFeedback({ text: "Nuovo link pronto. Il link precedente non funziona più.", tone: "success" });
    } catch (error) {
      setFeedback({ text: describeApiError(error), tone: "error" });
    }
  };

  return (
    <Card title="Invita il gruppo" actions={expired ? <Badge tone="amber">Scaduto</Badge> : null}>
      <div className="flex gap-2">
        <input
          readOnly
          value={url}
          aria-label="Link di invito"
          onFocus={(e) => e.currentTarget.select()}
          className="min-w-0 flex-1 rounded-lg border border-slate-300 bg-slate-50 px-3 py-2 text-sm"
        />
        <Button onClick={() => void copy()} disabled={expired}>
          Copia link
        </Button>
      </div>
      <p className="text-xs text-slate-500">
        {expired ? "Scaduto il" : "Valido fino al"} {formatDateTime(invite.invite_expires_at)}. Chi lo riceve vede
        un'anteprima del viaggio e può unirsi dopo aver creato un account.
      </p>
      <FormAlert message={feedback?.text ?? null} tone={feedback?.tone} />
      <ConfirmAction
        label="Genera un nuovo link"
        confirmLabel="Sì, genera un nuovo link"
        variant="secondary"
        description="Il link attuale smetterà subito di funzionare. Chi è già nel viaggio non perde l'accesso."
        onConfirm={regenerate}
      />
    </Card>
  );
}
