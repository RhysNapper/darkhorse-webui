import { describe, expect, it } from 'vitest';

import {
	dropPersistedSubagentStatuses,
	isLiveSubagentStatus,
	type SubagentStatus
} from './subagentStatus';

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

describe('dropPersistedSubagentStatuses', () => {
	it('removes the persisted liveness copy so reloaded rows are not treated as live', () => {
		const history = {
			messages: {
				a: { subagentStatuses: { deleg_1: { delegation_id: 'deleg_1', ended_at: null } } },
				b: { content: 'no statuses here' }
			}
		} as any;

		dropPersistedSubagentStatuses(history);

		expect('subagentStatuses' in history.messages.a).toBe(false);
		expect(history.messages.b.content).toBe('no statuses here');

		// the row survives via statusHistory, but with no live event it is not live
		const row = { delegation_id: 'deleg_1', ended_at: null } as any;
		const live = new Set(Object.keys(history.messages.a.subagentStatuses ?? {}));
		expect(isLiveSubagentStatus(row, live)).toBe(false);
	});
});
