import { describe, expect, it } from 'vitest';

import { isLiveSubagentStatus, type SubagentStatus } from './subagentStatus';

const unresolvedStatus: SubagentStatus = {
	delegation_id: 'deleg_test',
	parent_message_id: 'parent_message',
	name: 'Inspect the panel',
	activity: 'Running',
	started_at: 1754700000,
	ended_at: null,
	outcome: null
};

describe('isLiveSubagentStatus', () => {
	it('marks unresolved rehydrated rows as interrupted instead of live', () => {
		expect(isLiveSubagentStatus(unresolvedStatus, new Set())).toBe(false);
	});

	it('keeps a row live after its status event arrives in this page session', () => {
		expect(isLiveSubagentStatus(unresolvedStatus, new Set(['deleg_test']))).toBe(true);
	});
});
