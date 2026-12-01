<script setup lang="ts">
import {
  RAlert,
  RBtn,
  RCard,
  RChip,
  REmptyState,
  RProgressLinear,
  RSelect,
  RSkeletonBlock,
  RTabNav,
  RTable,
  RTextField,
  type RTableColumn,
  type RTabNavItem,
} from "@v2/lib";
import { computed, onMounted, onUnmounted, ref } from "vue";
import { useI18n } from "vue-i18n";
import requestsApi from "@/services/api/requests";
import type {
  RomarrCounts,
  RomarrHistoryItem,
  RomarrLookupItem,
  RomarrPlatform,
  RomarrQueueItem,
  RomarrWantedItem,
} from "@/services/api/requests";
import IndexShell from "@/v2/components/shared/IndexShell.vue";
import PageHeader from "@/v2/components/shared/PageHeader.vue";
import { useFetchState } from "@/v2/composables/useFetchState";
import { useSnackbar } from "@/v2/composables/useSnackbar";
import { errorMessage } from "@/v2/utils/errorMessage";

type Tab = "downloads" | "requests" | "history";
type WantedFilter = "all" | "wanted" | "failed";

const { t } = useI18n();
const snackbar = useSnackbar();

const { state: platforms, isLoading: platformsLoading } = useFetchState<
  RomarrPlatform[]
>(
  () => requestsApi.getPlatforms().then(({ data }) => data),
  [],
  { onError: (error) => console.error(error) },
);

const {
  state: queue,
  isLoading: queueLoading,
  error: queueError,
  execute: loadQueue,
} = useFetchState<RomarrQueueItem[]>(
  () => requestsApi.getQueue().then(({ data }) => data.items ?? []),
  [],
  { onError: (error) => console.error(error) },
);

const {
  state: wanted,
  isLoading: wantedLoading,
  error: wantedError,
  execute: loadWanted,
} = useFetchState<RomarrWantedItem[]>(
  () => requestsApi.getWanted().then(({ data }) => data.items ?? []),
  [],
  { onError: (error) => console.error(error) },
);

const {
  state: history,
  isLoading: historyLoading,
  error: historyError,
  execute: loadHistory,
} = useFetchState<RomarrHistoryItem[]>(
  () => requestsApi.getHistory(50).then(({ data }) => data.items ?? []),
  [],
  { onError: (error) => console.error(error) },
);

const { state: counts, execute: loadCounts } = useFetchState<RomarrCounts>(
  () => requestsApi.getCounts().then(({ data }) => data),
  {},
  { onError: (error) => console.error(error) },
);

const tab = ref<Tab>("downloads");
const game = ref("");
const platform = ref("");
const lookupItems = ref<RomarrLookupItem[]>([]);
const lookupConfigured = ref(true);
const searching = ref(false);
const requestBusy = ref<string | null>(null);
const searchNote = ref("");
const searchResult = ref<{ type: "success" | "error"; text: string } | null>(
  null,
);
const wantedFilter = ref<WantedFilter>("all");
const queueBusy = ref<number | null>(null);
const wantedBusy = ref<string | null>(null);
const importing = ref(false);
let queueTimer: number | undefined;

const tabs = computed<RTabNavItem<Tab>[]>(() => [
  {
    id: "downloads",
    label: "Downloads",
    icon: "mdi-download",
    badge: queue.value.length || null,
  },
  {
    id: "requests",
    label: "Open requests",
    icon: "mdi-tray-arrow-down",
    badge: wanted.value.length || null,
  },
  { id: "history", label: "History", icon: "mdi-history" },
]);

const summary = computed(() => {
  const parts = [];
  if (counts.value.games != null) {
    parts.push(`${counts.value.games} games in the library`);
  }
  parts.push(`${queue.value.length} downloading`);
  parts.push(`${wanted.value.length} open requests`);
  return parts.join(" · ");
});

const wantedFilters: { id: WantedFilter; label: string }[] = [
  { id: "all", label: "All" },
  { id: "wanted", label: "Wanted" },
  { id: "failed", label: "Failed" },
];

const filteredWanted = computed(() =>
  wanted.value.filter((item) => {
    if (wantedFilter.value === "failed") return Boolean(item.last_error);
    if (wantedFilter.value === "wanted") return !item.last_error;
    return true;
  }),
);

const historyRows = computed(() =>
  history.value.map((item, index) => ({
    id: index,
    when: formatDate(item.at),
    event: item.kind || "event",
    game: item.game || "—",
    platform: item.platform || "—",
    release: item.release || "—",
    indexer: item.indexer || "—",
  })),
);

const historyColumns: RTableColumn[] = [
  { key: "when", label: "When", width: "minmax(130px, 0.8fr)" },
  { key: "event", label: "Event", width: "120px" },
  { key: "game", label: "Game", width: "minmax(0, 1.4fr)" },
  { key: "platform", label: "Platform", width: "110px" },
  { key: "release", label: "Release", width: "minmax(0, 1.2fr)" },
  { key: "indexer", label: "Indexer", width: "120px" },
];

function formatDate(value?: string): string {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return date.toLocaleString([], {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function formatEta(seconds?: number | null): string {
  if (!Number.isFinite(seconds)) return "";
  return seconds! < 60
    ? `${Math.max(1, Math.round(seconds!))}s left`
    : `${Math.ceil(seconds! / 60)} min left`;
}

function formatSpeed(bytes?: number): string {
  return Number.isFinite(bytes)
    ? `${(bytes! / 1048576).toFixed(1)} MB/s`
    : "";
}

function stateColor(state: string): string {
  if (["imported", "available"].includes(state)) return "success";
  if (["failed", "import-failed"].includes(state)) return "danger";
  if (["downloading", "searching", "importing"].includes(state))
    return "primary";
  return "info";
}

function eventColor(event: string): string {
  if (["import", "imported", "grab", "grabbed"].includes(event))
    return "success";
  if (["failed", "import-failed", "error"].includes(event)) return "danger";
  return "info";
}

function requestKey(gameName: string, platformSlug: string): string {
  return `${gameName}::${platformSlug}`;
}

async function findGame() {
  const query = game.value.trim();
  if (query.length < 2) {
    searchNote.value = "Enter at least two characters.";
    return;
  }
  searching.value = true;
  searchNote.value = "";
  searchResult.value = null;
  try {
    const { data } = await requestsApi.lookup(query, platform.value);
    lookupConfigured.value = data.configured !== false;
    lookupItems.value = data.items ?? [];
    if (!lookupConfigured.value) {
      searchNote.value =
        "IGDB is not configured in ROMarr. Type the exact title and press Request.";
    } else if (!lookupItems.value.length) {
      searchNote.value =
        "No matching games. Try a shorter title, or type the exact title and press Request.";
    }
  } catch (error) {
    lookupItems.value = [];
    searchNote.value = errorMessage(error);
  } finally {
    searching.value = false;
  }
}

async function requestGame(gameName: string, platformSlug: string) {
  const title = gameName.trim();
  if (!title || !platformSlug) return;
  requestBusy.value = requestKey(title, platformSlug);
  searchNote.value = "";
  searchResult.value = null;
  try {
    const { data } = await requestsApi.requestGame(title, platformSlug);
    if (data.ok) {
      searchResult.value = {
        type: "success",
        text: `Grabbed ${data.release || "a release"} (${data.seeders ?? 0} seeders).`,
      };
      snackbar.success("Request grabbed.");
    } else {
      searchResult.value = {
        type: "error",
        text: data.error || "No usable release was found.",
      };
    }
    await Promise.all([loadQueue(), loadWanted(), loadCounts()]);
  } catch (error) {
    searchResult.value = { type: "error", text: errorMessage(error) };
  } finally {
    requestBusy.value = null;
  }
}

function requestTyped() {
  if (!game.value.trim()) {
    searchNote.value = "Enter a game title.";
    return;
  }
  if (!platform.value) {
    searchNote.value = "Select a platform.";
    return;
  }
  void requestGame(game.value, platform.value);
}

async function actQueue(index: number, action: "retry" | "remove") {
  if (queueBusy.value !== null) return;
  queueBusy.value = index;
  try {
    const { data } = await requestsApi.queueAction(index, action);
    snackbar.success(
      (data as { message?: string }).message ||
        (action === "retry" ? "Retried the request." : "Removed from the queue."),
    );
    await Promise.all([loadQueue(), loadCounts()]);
  } catch (error) {
    snackbar.error(errorMessage(error));
  } finally {
    queueBusy.value = null;
  }
}

async function removeWanted(item: RomarrWantedItem) {
  if (wantedBusy.value) return;
  if (!confirm(`Remove ${item.game} (${item.platform}) from requests?`)) return;
  wantedBusy.value = requestKey(item.game, item.platform);
  try {
    await requestsApi.removeWanted(item.game, item.platform);
    snackbar.success("Request removed.");
    await Promise.all([loadWanted(), loadCounts()]);
  } catch (error) {
    snackbar.error(errorMessage(error));
  } finally {
    wantedBusy.value = null;
  }
}

async function importCompleted() {
  importing.value = true;
  try {
    const { data } = await requestsApi.importCompleted();
    snackbar.success(data.message || "Import started.");
    window.setTimeout(() => {
      void loadQueue();
      void loadHistory();
    }, 2500);
  } catch (error) {
    snackbar.error(errorMessage(error));
  } finally {
    importing.value = false;
  }
}

onMounted(() => {
  queueTimer = window.setInterval(() => {
    if (tab.value === "downloads" && !document.hidden) void loadQueue();
  }, 5000);
});

onUnmounted(() => {
  if (queueTimer) window.clearInterval(queueTimer);
});
</script>

<template>
  <IndexShell>
    <template #header>
      <PageHeader :title="t('common.requests')" :count="counts.games ?? null" />
      <p class="requests-summary">{{ summary }}</p>
    </template>

    <div class="requests-page">
      <RCard class="requests-search" variant="flat">
        <div class="requests-search__head">
          <div>
            <h2>Request a game</h2>
            <p class="requests-hint">
              Search IGDB, pick a platform and ROMarr grabs the best release and
              files it into RomM.
            </p>
          </div>
          <!-- ROMarr's interactive search can grab releases IGDB lookup hides. -->
          <RBtn
            variant="outlined"
            size="small"
            prepend-icon="mdi-open-in-new"
            href="http://piccolo.tail493a98.ts.net:3005/#search"
            target="_blank"
          >
            Search in ROMarr
          </RBtn>
        </div>

        <div class="requests-search__row">
          <RTextField
            v-model="game"
            label="Game"
            placeholder="Super Mario World"
            density="comfortable"
            clearable
            @keyup.enter="findGame"
          />
          <RSelect
            v-model="platform"
            :items="platforms"
            item-title="name"
            item-value="slug"
            label="Platform"
            density="comfortable"
            :loading="platformsLoading"
            searchable
            search-placeholder="Search platforms"
            :item-search-terms="(item) => [item.slug]"
          />
          <div class="requests-search__actions">
            <RBtn
              variant="outlined"
              prepend-icon="mdi-magnify"
              :loading="searching"
              @click="findGame"
            >
              Find game
            </RBtn>
            <RBtn
              color="primary"
              prepend-icon="mdi-tray-arrow-down"
              :loading="requestBusy !== null"
              @click="requestTyped"
            >
              Request
            </RBtn>
          </div>
        </div>

        <RAlert
          v-if="searchNote"
          type="info"
          :text="searchNote"
          class="requests-search__notice"
        />
        <RAlert
          v-if="searchResult"
          :type="searchResult.type"
          :text="searchResult.text"
          class="requests-search__notice"
        />

        <div v-if="lookupItems.length" class="requests-search__results">
          <RCard
            v-for="item in lookupItems"
            :key="item.title"
            class="requests-search__result"
            variant="outlined"
          >
            <h3>
              {{ item.title }}
              <span v-if="item.year" class="requests-muted">
                ({{ item.year }})
              </span>
            </h3>
            <p v-if="item.summary" class="requests-hint">
              {{ item.summary }}
            </p>
            <div class="requests-search__options">
              <RBtn
                v-for="option in item.options"
                :key="`${item.title}-${option.slug}`"
                size="small"
                variant="outlined"
                :loading="
                  requestBusy === requestKey(item.title, option.slug)
                "
                :disabled="requestBusy !== null"
                @click="requestGame(item.title, option.slug)"
              >
                {{ option.name }}
                <span v-if="option.state" class="requests-muted">
                  · {{ option.state }}
                </span>
              </RBtn>
            </div>
          </RCard>
        </div>
      </RCard>

      <RTabNav v-model="tab" :items="tabs" />

      <div v-if="tab === 'downloads'" class="requests-section">
        <div class="requests-toolbar">
          <RBtn
            variant="outlined"
            prepend-icon="mdi-tray-arrow-down"
            :loading="importing"
            @click="importCompleted"
          >
            Import completed
          </RBtn>
          <RBtn
            variant="text"
            prepend-icon="mdi-refresh"
            :loading="queueLoading"
            @click="loadQueue()"
          >
            Refresh
          </RBtn>
        </div>

        <RAlert
          v-if="queueError"
          type="error"
          :text="errorMessage(queueError)"
        />

        <div v-if="queueLoading && !queue.length" class="requests-grid">
          <RSkeletonBlock
            v-for="n in 3"
            :key="`queue-skeleton-${n}`"
            height="150px"
            rounded="lg"
          />
        </div>

        <REmptyState
          v-else-if="!queue.length"
          icon="mdi-download-off-outline"
          title="No downloads in flight"
          hint="Requests waiting on a release stay in Open requests."
        />

        <div v-else class="requests-grid">
          <RCard
            v-for="(item, index) in queue"
            :key="`${item.platform}-${item.game}-${index}`"
            class="requests-card"
            variant="flat"
          >
            <div class="requests-card__head">
              <h3>{{ item.game }}</h3>
              <RChip :color="stateColor(item.state)" size="small">
                {{ item.state }}
              </RChip>
            </div>
            <p class="requests-muted">
              {{ item.platform }}
              <template v-if="item.release"> · {{ item.release }}</template>
            </p>
            <RProgressLinear
              v-if="Number.isFinite(item.progress)"
              :model-value="item.progress ?? 0"
              :height="6"
            />
            <p class="requests-muted">
              <template v-if="Number.isFinite(item.progress)">
                {{ (item.progress ?? 0).toFixed(1) }}%
              </template>
              <template v-if="formatEta(item.eta)">
                · {{ formatEta(item.eta) }}
              </template>
              <template v-if="formatSpeed(item.speed)">
                · {{ formatSpeed(item.speed) }}
              </template>
              <template v-if="item.seeders">
                · {{ item.seeders }} seeders
              </template>
            </p>
            <p v-if="item.detail" class="requests-muted">
              {{ item.detail }}
            </p>
            <div class="requests-card__actions">
              <RBtn
                v-if="['failed', 'import-failed'].includes(item.state)"
                size="small"
                variant="outlined"
                :disabled="queueBusy !== null"
                :loading="queueBusy === index"
                @click="actQueue(index, 'retry')"
              >
                Retry
              </RBtn>
              <RBtn
                size="small"
                variant="text"
                color="danger"
                :disabled="queueBusy !== null"
                :loading="queueBusy === index"
                @click="actQueue(index, 'remove')"
              >
                Remove
              </RBtn>
            </div>
          </RCard>
        </div>
      </div>

      <div v-else-if="tab === 'requests'" class="requests-section">
        <div class="requests-toolbar">
          <RBtn
            v-for="filter in wantedFilters"
            :key="filter.id"
            size="small"
            :variant="wantedFilter === filter.id ? 'flat' : 'outlined'"
            :active="wantedFilter === filter.id"
            @click="wantedFilter = filter.id"
          >
            {{ filter.label }}
          </RBtn>
          <RBtn
            variant="text"
            prepend-icon="mdi-refresh"
            :loading="wantedLoading"
            @click="loadWanted()"
          >
            Refresh
          </RBtn>
        </div>

        <RAlert
          v-if="wantedError"
          type="error"
          :text="errorMessage(wantedError)"
        />

        <div v-if="wantedLoading && !wanted.length" class="requests-grid">
          <RSkeletonBlock
            v-for="n in 3"
            :key="`wanted-skeleton-${n}`"
            height="140px"
            rounded="lg"
          />
        </div>

        <REmptyState
          v-else-if="!filteredWanted.length"
          icon="mdi-tray-arrow-down"
          :title="
            wanted.length
              ? 'No requests match this filter.'
              : 'No open requests'
          "
          hint="Games you request appear here until ROMarr files them."
        />

        <div v-else class="requests-grid">
          <RCard
            v-for="item in filteredWanted"
            :key="`${item.platform}-${item.game}`"
            class="requests-card"
            variant="flat"
          >
            <div class="requests-card__head">
              <h3>{{ item.game }}</h3>
              <RChip
                :color="item.last_error ? 'danger' : 'primary'"
                size="small"
              >
                {{ item.last_error ? "Failed" : "Wanted" }}
              </RChip>
            </div>
            <p class="requests-muted">
              {{ item.platform }} · added {{ formatDate(item.added) }} ·
              {{ item.attempts ?? 0 }} attempts
            </p>
            <p v-if="item.last_error" class="requests-error">
              {{ item.last_error }}
            </p>
            <p class="requests-muted">
              {{
                item.monitored === false
                  ? "Wishlist · automatic searches off"
                  : "Automatic searches on"
              }}
              <template v-if="item.searched_at">
                · last searched {{ formatDate(item.searched_at) }}
              </template>
            </p>
            <div class="requests-card__actions">
              <RBtn
                size="small"
                variant="text"
                color="danger"
                :disabled="wantedBusy !== null"
                :loading="
                  wantedBusy === requestKey(item.game, item.platform)
                "
                @click="removeWanted(item)"
              >
                Remove
              </RBtn>
            </div>
          </RCard>
        </div>
      </div>

      <div v-else class="requests-section">
        <div class="requests-toolbar">
          <RBtn
            variant="text"
            prepend-icon="mdi-refresh"
            :loading="historyLoading"
            @click="loadHistory()"
          >
            Refresh
          </RBtn>
        </div>

        <RAlert
          v-if="historyError"
          type="error"
          :text="errorMessage(historyError)"
        />

        <RTable
          :columns="historyColumns"
          :items="historyRows"
          item-key="id"
          :loading="historyLoading"
          empty-icon="mdi-history"
          empty-message="No history yet."
          min-width="760px"
        >
          <template #cell.event="{ row }">
            <RChip :color="eventColor(row.event)" size="small">
              {{ row.event }}
            </RChip>
          </template>
        </RTable>
      </div>
    </div>
  </IndexShell>
</template>

<style scoped>
.requests-summary {
  margin: 0;
  padding-bottom: 18px;
  color: var(--r-color-fg-muted);
  font-size: var(--r-font-size-sm);
}

.requests-page {
  display: flex;
  flex-direction: column;
  gap: var(--r-space-4);
}

.requests-search {
  padding: var(--r-space-4);
}

.requests-search__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--r-space-3);
  margin-bottom: var(--r-space-3);
}

.requests-search__head h2 {
  margin: 0;
  color: var(--r-color-fg-heading);
  font-size: var(--r-font-size-xl);
}

.requests-hint {
  margin: 6px 0 0;
  color: var(--r-color-fg-muted);
  font-size: var(--r-font-size-sm);
  line-height: 1.45;
}

.requests-muted {
  margin: 0;
  color: var(--r-color-fg-muted);
  font-size: var(--r-font-size-sm);
}

.requests-error {
  margin: 0;
  color: var(--r-color-danger);
  font-size: var(--r-font-size-sm);
}

.requests-search__row {
  display: grid;
  grid-template-columns: minmax(220px, 2fr) minmax(180px, 1fr) auto;
  gap: var(--r-space-3);
  align-items: end;
}

.requests-search__actions {
  display: flex;
  gap: var(--r-space-2);
  padding-bottom: 4px;
}

.requests-search__notice {
  margin-top: var(--r-space-3);
}

.requests-search__results {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: var(--r-space-3);
  margin-top: var(--r-space-4);
}

.requests-search__result {
  padding: var(--r-space-3);
}

.requests-search__result h3 {
  margin: 0;
  color: var(--r-color-fg-heading);
  font-size: var(--r-font-size-md);
}

.requests-search__options {
  display: flex;
  flex-wrap: wrap;
  gap: var(--r-space-2);
  margin-top: var(--r-space-3);
}

.requests-section {
  display: flex;
  flex-direction: column;
  gap: var(--r-space-3);
}

.requests-toolbar {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: var(--r-space-2);
}

.requests-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: var(--r-space-4);
}

.requests-card {
  display: flex;
  flex-direction: column;
  gap: var(--r-space-2);
  padding: var(--r-space-4);
}

.requests-card__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--r-space-2);
}

.requests-card__head h3 {
  margin: 0;
  color: var(--r-color-fg-heading);
  font-size: var(--r-font-size-md);
  overflow-wrap: anywhere;
}

.requests-card__actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--r-space-2);
  margin-top: auto;
  padding-top: var(--r-space-2);
}

@media (max-width: 900px) {
  .requests-search__head {
    flex-wrap: wrap;
  }
  .requests-search__row {
    grid-template-columns: 1fr;
  }
  .requests-search__actions {
    padding-bottom: 0;
  }
}
</style>
