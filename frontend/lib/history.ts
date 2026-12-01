// Conversation history: pure functions, so they can be tested without a browser.
// Saved in this browser only (localStorage). v1 stored one question per item; v2 stores conversations.
import type { Conversation, Turn } from "./types.ts";

export const HISTORY_KEY = "groundwork.history.v2";
export const OLD_HISTORY_KEY = "groundwork.history.v1";
export const MAX_CONVERSATIONS = 25;
export const MAX_TURNS = 20; // per conversation; older questions drop off the top

const running = (t: Turn) => t.status === "searching" || t.status === "answering" || t.status === "checking";

/** Read saved history. Falls back to the v1 list (each old question becomes a one-question conversation). */
export function loadHistory(v2: string | null, v1: string | null): Conversation[] {
  try {
    if (v2) {
      const convs = JSON.parse(v2) as Conversation[];
      if (Array.isArray(convs)) return convs.filter((c) => c && Array.isArray(c.turns) && c.turns.length > 0);
    }
    if (v1) {
      const turns = JSON.parse(v1) as Turn[];
      if (Array.isArray(turns)) return turns.map((t) => ({ id: t.id, turns: [t], updatedAt: t.askedAt }));
    }
  } catch {
    /* corrupt history: start empty */
  }
  return [];
}

/** Add a question to a conversation (or start a new one when convId is null or unknown). Newest conversation first. */
export function addTurn(
  convs: Conversation[],
  convId: string | null,
  turn: Turn,
  newId: () => string,
): { convs: Conversation[]; convId: string } {
  const current = convId ? convs.find((c) => c.id === convId) : undefined;
  const conv: Conversation = current
    ? { ...current, turns: [...current.turns, turn].slice(-MAX_TURNS), updatedAt: turn.askedAt }
    : { id: newId(), turns: [turn], updatedAt: turn.askedAt };
  return { convs: [conv, ...convs.filter((c) => c.id !== conv.id)], convId: conv.id };
}

/** Change one question (found by its id) wherever it is. */
export function updateTurn(convs: Conversation[], turnId: string, fn: (t: Turn) => Turn): Conversation[] {
  return convs.map((c) =>
    c.turns.some((t) => t.id === turnId) ? { ...c, turns: c.turns.map((t) => (t.id === turnId ? fn(t) : t)) } : c,
  );
}

/** What gets saved: finished questions only (a reload can't resume a stream), no empty conversations, capped. */
export function toSaved(convs: Conversation[]): Conversation[] {
  return convs
    .map((c) => ({ ...c, turns: c.turns.filter((t) => !running(t)) }))
    .filter((c) => c.turns.length > 0)
    .slice(0, MAX_CONVERSATIONS);
}

/** Day 8 (R5): earlier turns sent with a new question in the same thread, so the agent's Route step can rewrite a
 * follow-up ("and who owns it?") into a standalone question. Only finished answers, the last 3, each answer cut to
 * 2,000 characters (the server reads 1,500). The R3 pipeline ignores them. */
export const FOLLOW_UP_TURNS = 3;
export const FOLLOW_UP_ANSWER_CHARS = 2000;

export function followUpHistory(turns: Turn[]): { question: string; answer: string }[] {
  return turns
    .filter((t) => t.status === "done" && t.text.trim() !== "")
    .slice(-FOLLOW_UP_TURNS)
    .map((t) => ({ question: t.question, answer: t.text.slice(0, FOLLOW_UP_ANSWER_CHARS) }));
}
