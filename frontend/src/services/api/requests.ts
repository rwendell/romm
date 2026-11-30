import api from "@/services/api";

export interface RomarrPlatform {
  slug: string;
  name: string;
  parts?: boolean;
}

export interface RomarrLookupOption {
  slug: string;
  name: string;
  state?: string;
}

export interface RomarrLookupItem {
  title: string;
  year?: number;
  summary?: string;
  options: RomarrLookupOption[];
}

export interface RomarrLookupResponse {
  configured?: boolean;
  items: RomarrLookupItem[];
}

export interface RomarrRequestResult {
  ok?: boolean;
  release?: string;
  seeders?: number;
  error?: string;
}

export interface RomarrQueueItem {
  game: string;
  platform: string;
  release?: string;
  seeders?: number;
  state: string;
  progress?: number | null;
  eta?: number | null;
  speed?: number;
  detail?: string;
}

export interface RomarrQueueResponse {
  items: RomarrQueueItem[];
  max_queue?: number;
}

export interface RomarrWantedItem {
  game: string;
  platform: string;
  added?: string;
  attempts?: number;
  last_error?: string;
  searched_at?: string;
  monitored?: boolean;
}

export interface RomarrWantedResponse {
  items: RomarrWantedItem[];
}

export interface RomarrHistoryItem {
  at?: string;
  kind?: string;
  game?: string;
  platform?: string;
  release?: string;
  indexer?: string;
  detail?: string;
}

export interface RomarrHistoryResponse {
  items: RomarrHistoryItem[];
}

export interface RomarrCounts {
  games?: number;
  missing?: number;
  queued?: number;
}

async function getPlatforms() {
  return api.get<RomarrPlatform[]>("/requests/platforms");
}

async function lookup(query: string, platform: string) {
  return api.get<RomarrLookupResponse>("/requests/lookup", {
    params: { q: query, ...(platform ? { platform } : {}) },
  });
}

async function requestGame(game: string, platform: string) {
  return api.post<RomarrRequestResult>("/requests", { game, platform });
}

async function getQueue() {
  return api.get<RomarrQueueResponse>("/requests/queue");
}

async function queueAction(index: number, action: "retry" | "remove") {
  return api.post("/requests/queue/action", { index, action });
}

async function importCompleted() {
  return api.post<{ message?: string }>("/requests/import");
}

async function getWanted() {
  return api.get<RomarrWantedResponse>("/requests/wanted");
}

async function removeWanted(game: string, platform: string) {
  return api.delete("/requests/wanted", { params: { game, platform } });
}

async function getHistory(limit = 50) {
  return api.get<RomarrHistoryResponse>("/requests/history", {
    params: { limit },
  });
}

async function getCounts() {
  return api.get<RomarrCounts>("/requests/counts");
}

export default {
  getPlatforms,
  lookup,
  requestGame,
  getQueue,
  queueAction,
  importCompleted,
  getWanted,
  removeWanted,
  getHistory,
  getCounts,
};
