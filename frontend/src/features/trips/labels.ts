import type { MemberRole, ParticipationStatus } from "./api";

export const ROLE_LABELS: Record<MemberRole, string> = {
  ADMIN: "Admin",
  EDITOR: "Editor",
  VIEWER: "Solo lettura",
};

export const ROLE_DESCRIPTIONS: Record<MemberRole, string> = {
  ADMIN: "Admin: gestisce viaggio, inviti e ruoli",
  EDITOR: "Editor: propone, vota e registra spese",
  VIEWER: "Solo lettura: vede l'itinerario confermato",
};

export const STATUS_LABELS: Record<ParticipationStatus, string> = {
  CONFIRMED: "Confermato",
  MAYBE: "In forse",
  WITHDRAWN_OPEN_BALANCE: "Ritirato (saldo aperto)",
  LEFT: "Uscito",
};
