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
