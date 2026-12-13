import type { GroupSemaphore } from "./api";
import { SEMAPHORE_STYLES } from "./labels";

export function SemaphorePill({ semaphore }: { semaphore: Pick<GroupSemaphore, "status" | "message"> }) {
  const style = SEMAPHORE_STYLES[semaphore.status];
  return (
    <span className={`inline-flex items-center gap-2 rounded-full border px-3 py-1 text-sm font-medium ${style.pill}`}>
      <span aria-hidden="true" className={`size-2.5 rounded-full ${style.dot}`} />
      <span>
        <span className="sr-only">Semaforo {style.label}: </span>
        {semaphore.message}
      </span>
    </span>
  );
}
