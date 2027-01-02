import { keepPreviousData, useInfiniteQuery, useIsMutating, useMutation, useQuery } from "@tanstack/react-query";

import { API_BASE, client, unwrap } from "@/shared/api/client";
import { finishedJob } from "@/shared/api/jobs";
import { queryClient } from "@/shared/api/queryClient";
import { queryKeys } from "@/shared/api/queryKeys";
import type { components, operations } from "@/shared/api/schema";

import { readPicture } from "./readPicture";

type Schemas = components["schemas"];

/** A saved ad. */
export type Ad = Schemas["AdRead"];
/** One line of an ad's history. */
export type AdVersion = Schemas["AdVersionRead"];
/** What the latest check run found. */
export type Verification = Schemas["VerificationRead"];
/** One result of a check run. */
export type Check = Schemas["CheckRead"];
/** Where an ad is in its life. */
export type AdState = NonNullable<NonNullable<operations["list_ads"]["parameters"]["query"]>["status"]>;

/** Which ads the gallery shows. */
export interface AdFilters {
  status?: AdState;
  product_id?: number;
}

const GALLERY_PAGE = 24;
const HISTORY_PAGE = 6;

const PATH = "/api/v1/ads/{ad_id}";
const at = (ad_id: number) => ({ params: { path: { ad_id } } });
const checkKey = (id: number) => [...queryKeys.ads.all, "check", id];
const nextCursor = (page: { next_cursor: string | null }) => page.next_cursor ?? undefined;

/**
 * The person's ads, newest first, one page after another. They are asked for again each time the gallery opens, because
 * the editor changes ads without telling this cache.
 */
export const useGallery = (filters: AdFilters) =>
  useInfiniteQuery({
    queryKey: queryKeys.ads.list({ ...filters }),
    queryFn: ({ pageParam: cursor, signal }) =>
      unwrap(client.GET("/api/v1/ads", { params: { query: { ...filters, limit: GALLERY_PAGE, cursor } }, signal })),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: nextCursor,
    refetchOnMount: "always",
  });

/** One ad. */
export const useAd = (id: number) =>
  useQuery({
    queryKey: queryKeys.ads.detail(id),
    queryFn: ({ signal }) => unwrap(client.GET(PATH, { ...at(id), signal })),
    refetchOnMount: "always",
  });

/** The versions of an ad, newest first. */
export const useHistory = (id: number) =>
  useInfiniteQuery({
    queryKey: [...queryKeys.ads.detail(id), "versions"],
    queryFn: ({ pageParam: cursor, signal }) =>
      unwrap(
        client.GET(`${PATH}/versions`, {
          params: { path: { ad_id: id }, query: { limit: HISTORY_PAGE, cursor } },
          signal,
        }),
      ),
    initialPageParam: undefined as string | undefined,
    getNextPageParam: nextCursor,
    placeholderData: keepPreviousData,
    refetchOnMount: "always",
  });

/** Asks again for an ad, its history and every list it may be in. */
function refresh(id: number): void {
  void queryClient.invalidateQueries({ queryKey: queryKeys.ads.detail(id) });
  void queryClient.invalidateQueries({ queryKey: queryKeys.ads.list() });
}

/**
 * Checks an ad each time its page opens: the product may have changed since the last check, and a price that is no
 * longer right takes the approval back.
 */
export const useCheck = (id: number) =>
  useQuery({
    queryKey: checkKey(id),
    queryFn: async () => {
      const found = await unwrap(client.POST(`${PATH}/verify`, at(id)));
      refresh(id); // the check decides the ad's status
      return found;
    },
    retry: false,
    refetchOnMount: "always",
    refetchOnWindowFocus: false,
    refetchOnReconnect: false,
  });

const fixKey = (id: number) => [...queryKeys.ads.all, "fix", id];

/** Repairs the problems of these rules. The server saves the repaired ad as a new version and checks it. */
export const useFix = (id: number) =>
  useMutation({
    mutationKey: fixKey(id),
    mutationFn: (rules: string[]) => unwrap(client.POST(`${PATH}/fix`, { ...at(id), body: { rules } })),
    onSuccess: ({ ad, verification }) => {
      queryClient.setQueryData(checkKey(id), verification);
      queryClient.setQueryData(queryKeys.ads.detail(id), ad);
      refresh(id);
    },
    onError: () => queryClient.invalidateQueries({ queryKey: checkKey(id) }), // the ad may have changed meanwhile
  });

/** Whether the ad is being repaired right now. */
export const useIsFixing = (id: number): boolean => useIsMutating({ mutationKey: fixKey(id) }) > 0;

/**
 * Reads the words back out of the picture in this browser and has the server judge what was read. Only the text goes to
 * the server; its answer is the check of the ad with one more result.
 */
export const useReadBack = (id: number, say: (text: string) => void) =>
  useMutation({
    mutationFn: async () => {
      const { version_no, words } = await unwrap(client.GET(`${PATH}/words`, at(id)));
      const path = { ad_id: id, version_no };
      const picture = await unwrap(
        client.GET(`${PATH}/versions/{version_no}/image`, {
          params: { path, query: { direct: true } },
          parseAs: "blob",
        }),
      );
      const read = await readPicture(picture, words, say);
      return unwrap(client.POST(`${PATH}/versions/{version_no}/findings`, { params: { path }, body: { words: read } }));
    },
    onSuccess: (found) => {
      queryClient.setQueryData(checkKey(id), found);
    },
  });

/** Has an AI look at the finished picture of the version the ad shows now. Its opinion is added to the check. */
export const useAskOpinion = (id: number) =>
  useMutation({
    mutationFn: async () => {
      const versions = await unwrap(
        client.GET(`${PATH}/versions`, { params: { path: { ad_id: id }, query: { limit: 1 } } }),
      );
      const version_no = versions.items[0]?.version_no ?? 1; // the newest is the one that is shown
      const params = { path: { ad_id: id, version_no }, header: { prefer: "respond-async" } };
      const answer = await unwrap(client.POST(`${PATH}/versions/{version_no}/opinion`, { params }));
      if (!("job_id" in answer)) return answer;
      await finishedJob(answer.job_id);
      return unwrap(client.GET(`${PATH}/verification`, at(id)));
    },
    onSuccess: (found) => {
      queryClient.setQueryData(checkKey(id), found);
    },
  });

/** Approves the version the ad shows now. */
export const useApprove = (id: number) =>
  useMutation({
    mutationFn: () => unwrap(client.POST(`${PATH}/approve`, at(id))),
    onSuccess: (ad) => {
      queryClient.setQueryData(queryKeys.ads.detail(id), ad);
      refresh(id);
    },
    onError: () => queryClient.invalidateQueries({ queryKey: checkKey(id) }), // the ad changed meanwhile
  });

/** Goes back to an earlier version, which becomes a new one that has to be checked and approved. */
export const useRevert = (id: number) =>
  useMutation({
    mutationFn: (version_no: number) =>
      unwrap(client.POST(`${PATH}/versions/{version_no}/revert`, { params: { path: { ad_id: id, version_no } } })),
    onSuccess: (ad) => {
      queryClient.setQueryData(queryKeys.ads.detail(id), ad);
      refresh(id);
      return queryClient.invalidateQueries({ queryKey: checkKey(id) });
    },
  });

/** The approved picture as a file. The server gives it only while the approval is valid, and counts it as a download. */
export async function fetchApproved(id: number): Promise<Blob> {
  try {
    return await unwrap(client.GET(`${PATH}/download`, { ...at(id), parseAs: "blob" }));
  } catch (error) {
    refresh(id); // the approval may be gone
    throw error;
  }
}

/** The address of an ad's picture. It changes with the ad, so no old picture is shown. */
export const pictureUrl = ({ id, updated_at }: Ad): string =>
  `${API_BASE}/ads/${String(id)}/image?v=${encodeURIComponent(updated_at)}`;

/** The address of the picture of one version. */
export const versionUrl = (id: number, versionNo: number): string =>
  `${API_BASE}/ads/${String(id)}/versions/${String(versionNo)}/image`;
