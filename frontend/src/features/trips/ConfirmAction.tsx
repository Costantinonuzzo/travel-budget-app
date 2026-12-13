import { type ReactNode, useState } from "react";
import { Button } from "@/components/ui";

interface ConfirmActionProps {
  label: string;
  confirmLabel: string;
  description: ReactNode;
  variant?: "danger" | "secondary";
  onConfirm: () => Promise<void>;
}

/** Azione distruttiva in due passi, senza finestre di dialogo del browser. */
export function ConfirmAction({ label, confirmLabel, description, variant = "danger", onConfirm }: ConfirmActionProps) {
  const [asking, setAsking] = useState(false);
  const [pending, setPending] = useState(false);

  if (!asking) {
    return (
      <Button variant="secondary" onClick={() => setAsking(true)}>
        {label}
      </Button>
    );
  }

  const confirm = async () => {
    setPending(true);
    try {
      await onConfirm();
    } finally {
      setPending(false);
      setAsking(false);
    }
  };

  return (
    <div className="space-y-3 rounded-xl border border-red-200 bg-red-50 p-4">
      <p className="text-sm text-red-800">{description}</p>
      <div className="flex flex-wrap gap-2">
        <Button variant={variant} pending={pending} onClick={() => void confirm()}>
          {confirmLabel}
        </Button>
        <Button variant="ghost" disabled={pending} onClick={() => setAsking(false)}>
          Annulla
        </Button>
      </div>
    </div>
  );
}
