import { type QueryKey, useMutation } from "@tanstack/react-query";
import { useRef } from "react";

import { queryClient } from "./queryClient";

/** A record that a person can archive and restore. */
export interface Archivable {
  id: number;
  is_archived: boolean;
}

/** Puts a record in a list the page is showing: in place of its older self, else at the end. */
function show(listKey: QueryKey, row: Archivable): void {
  queryClient.setQueryData<Archivable[]>(listKey, (rows) =>
    rows?.some(({ id }) => id === row.id) ? rows.map((old) => (old.id === row.id ? row : old)) : rows?.concat(row),
  );
}

/** Shows what the server answered at once, then asks for the whole list again. */
function changed(listKey: QueryKey, row: Archivable): void {
  show(listKey, row);
  void queryClient.invalidateQueries({ queryKey: listKey });
}

/**
 * Archives a record. The page shows it at once, because nothing is lost and the server hardly ever refuses; when it does,
 * the record comes back.
 */
export function useArchive<Row extends Archivable>(listKey: QueryKey, send: (id: number) => Promise<Row>) {
  const mutationKey = ["archive", ...listKey];
  return useMutation({
    mutationKey,
    mutationFn: ({ id }: Row) => send(id),
    onMutate: async (row) => {
      await queryClient.cancelQueries({ queryKey: listKey }); // an older answer would undo it
      show(listKey, { ...row, is_archived: true });
    },
    onSuccess: (saved) => {
      show(listKey, saved);
    },
    onError: (_error, row) => {
      show(listKey, row);
    },
    onSettled: () => {
      // While another one is on its way, a fresh list would show that one as not archived.
      if (queryClient.isMutating({ mutationKey }) === 1) void queryClient.invalidateQueries({ queryKey: listKey });
    },
  });
}

/** Restores a record. It waits for the server, which refuses when the name has been taken meanwhile. */
export function useRestore<Row extends Archivable>(listKey: QueryKey, send: (id: number) => Promise<Row>) {
  return useMutation({
    mutationFn: ({ id }: Row) => send(id),
    onSuccess: (row) => {
      changed(listKey, row);
    },
  });
}

/** The details were saved, but the picture that came with them was not; `cause` says why. */
export class PictureError extends Error {
  constructor(cause: unknown) {
    super("The picture was not saved", { cause });
    this.name = "PictureError";
  }
}

/** What a form sends: its fields and, when one was chosen, a picture. */
export interface FormContent<Body> {
  body: Body;
  picture: File | null;
}

/** A remark of the server about a picture it accepted. */
export interface PictureRemark {
  code: string;
  message: string;
}

/** How one kind of record is saved. */
export interface SaveCalls<Row, Body> {
  create: (body: Body) => Promise<Row>;
  update: (id: number, body: Body) => Promise<Row>;
  /** Left out for records without a picture. */
  upload?: (id: number, picture: File) => Promise<{ row: Row; warnings: PictureRemark[] }>;
}

/**
 * Saves a form: first the fields, then the picture. After a refused picture (a {@link PictureError}) the next try changes
 * the record that was made and does not make a second one.
 *
 * @param start - The record being changed; null for a new one.
 * @returns A mutation that gives the server's remarks about the picture.
 */
export function useSave<Row extends Archivable, Body>(
  listKey: QueryKey,
  start: Row | null,
  { create, update, upload }: SaveCalls<Row, Body>,
) {
  const id = useRef(start?.id ?? null);
  return useMutation({
    mutationFn: async ({ body, picture }: FormContent<Body>): Promise<PictureRemark[]> => {
      const saved = id.current === null ? await create(body) : await update(id.current, body);
      id.current = saved.id;
      changed(listKey, saved);
      if (!picture || !upload) return [];
      try {
        const { row, warnings } = await upload(saved.id, picture);
        changed(listKey, row);
        return warnings;
      } catch (error) {
        throw new PictureError(error);
      }
    },
  });
}
