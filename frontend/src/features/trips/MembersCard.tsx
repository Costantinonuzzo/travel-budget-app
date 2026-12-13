import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { describeApiError } from "@/api/errors";
import { Badge, Card, FormAlert, InlineSpinner } from "@/components/ui";
import { itemKeys } from "@/features/board-itinerary/api";
import { budgetKeys } from "@/features/budget/api";
import { useAuthStore } from "@/stores/authStore";
import { formatMoney } from "@/utils/money";
import { changeMemberRole, type Member, type MemberRole, membersQuery, type TripDetail, tripKeys } from "./api";
import { ROLE_DESCRIPTIONS, ROLE_LABELS, STATUS_LABELS } from "./labels";

const ROLES: MemberRole[] = ["ADMIN", "EDITOR", "VIEWER"];

function RoleSelect({ member, onChange, disabled }: { member: Member; onChange: (role: MemberRole) => void; disabled: boolean }) {
  return (
    <select
      aria-label={`Ruolo di ${member.display_name}`}
      value={member.role}
      disabled={disabled}
      onChange={(e) => onChange(e.target.value as MemberRole)}
      className="rounded-lg border border-slate-300 bg-white px-2 py-1 text-xs"
    >
      {ROLES.map((role) => (
        <option key={role} value={role} title={ROLE_DESCRIPTIONS[role]}>
          {ROLE_LABELS[role]}
        </option>
      ))}
    </select>
  );
}

export function MembersCard({ trip }: { trip: TripDetail }) {
  const queryClient = useQueryClient();
  const myId = useAuthStore((s) => s.user?.id);
  const { data: members, isPending, error } = useQuery(membersQuery(trip.id));
  const [roleError, setRoleError] = useState<string | null>(null);
  const [changing, setChanging] = useState<string | null>(null);
  const isAdmin = trip.my_role === "ADMIN";

  const onRoleChange = async (member: Member, role: MemberRole) => {
    setRoleError(null);
    setChanging(member.user_id);
    try {
      await changeMemberRole(trip.id, member.user_id, role);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: tripKeys.members(trip.id) }),
        queryClient.invalidateQueries({ queryKey: tripKeys.detail(trip.id) }),
        queryClient.invalidateQueries({ queryKey: tripKeys.all }),
        // I VIEWER non contano nelle quote a testa
        queryClient.invalidateQueries({ queryKey: itemKeys.list(trip.id) }),
        queryClient.invalidateQueries({ queryKey: budgetKeys.all(trip.id) }),
      ]);
    } catch (err) {
      setRoleError(describeApiError(err));
    } finally {
      setChanging(null);
    }
  };

  return (
    <Card title={`Partecipanti (${trip.member_count})`}>
      {isPending ? <InlineSpinner /> : null}
      {error ? <FormAlert message={describeApiError(error)} /> : null}
      <FormAlert message={roleError} />
      {members ? (
        <ul className="divide-y divide-slate-100">
          {members.map((member) => (
            <li key={member.user_id} className="flex items-center justify-between gap-3 py-2.5">
              <div>
                <p className="text-sm font-medium">
                  {member.display_name}
                  {member.user_id === myId ? <span className="font-normal text-slate-500"> (tu)</span> : null}
                </p>
                <p className="text-xs text-slate-500">
                  {STATUS_LABELS[member.participation_status]}
                  {member.personal_budget_limit
                    ? ` · budget ${formatMoney(member.personal_budget_limit, trip.base_currency)}`
                    : null}
                </p>
              </div>
              {isAdmin ? (
                <RoleSelect
                  member={member}
                  disabled={changing !== null}
                  onChange={(role) => void onRoleChange(member, role)}
                />
              ) : (
                <Badge tone={member.role === "ADMIN" ? "emerald" : "slate"}>{ROLE_LABELS[member.role]}</Badge>
              )}
            </li>
          ))}
        </ul>
      ) : null}
      {trip.budget_visibility === "PRIVATE" ? (
        <p className="text-xs text-slate-500">I budget degli altri sono privati: ognuno vede solo il proprio.</p>
      ) : null}
    </Card>
  );
}
