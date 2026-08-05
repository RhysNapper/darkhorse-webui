<!--
  DarkHorse fork · Wave A (P4-core)

  Chat tab: thin wrapper around the existing Chat component. Behavior is
  preserved 100% — this file exists only so the Chat tab slots into the
  ProjectTabs dynamic-import scheme.
-->
<script lang="ts">
	import Chat from '$lib/components/chat/Chat.svelte';

	// Accepted for prop-shape consistency with the other tabs (ProjectTabs
	// passes `folder` to whichever tab is mounted); unused here since Chat's
	// existing behavior is preserved 100% as-is.
	export const folder: any = undefined;
</script>

<Chat />
