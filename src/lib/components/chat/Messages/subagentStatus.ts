export type SubagentStatus = {
	delegation_id: string;
	parent_message_id: string;
	name: string;
	activity: string;
	started_at: number;
	ended_at: number | null;
	outcome: 'success' | 'error' | 'cancelled' | null;
};

export const isLiveSubagentStatus = (
	status: SubagentStatus,
	liveDelegationIds: ReadonlySet<string>
): boolean => status.ended_at == null && liveDelegationIds.has(status.delegation_id);

// A persisted history carries `subagentStatuses` on each message, but that field is a
// page-session liveness signal, not a durable record. Restoring it after a reload would
// mark rows from a dead process as live. Strip it on load; the durable copy lives in
// each message's statusHistory.
export const dropPersistedSubagentStatuses = (history: {
	messages?: Record<string, { subagentStatuses?: unknown }>;
}): void => {
	for (const message of Object.values(history?.messages ?? {})) {
		if (message && 'subagentStatuses' in message) {
			delete message.subagentStatuses;
		}
	}
};
