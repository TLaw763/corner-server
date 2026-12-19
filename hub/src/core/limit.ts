/**
 * Slows down password guessing (T-022). Each sign-in is counted *before*
 * Jellyfin is asked, so requests sent all at once can't get past the limit.
 * After `max` tries for one username within `windowMs`, the next one waits
 * until `waitMs` after the last. A successful sign-in clears the username.
 *
 * Per username only. There is no limit across all usernames: the hub can't
 * see a client's real address (no proxy in front; X-Forwarded-For is whatever
 * the client sends), and a global limit would let anyone on the network lock
 * the whole household out. `max` stays below Jellyfin's own lockout (by
 * default it disables an account after 3 wrong passwords, 5 for admins), so
 * the hub's wait comes first. Kept in memory: a restart forgets it.
 */

export interface LimitOptions {
  max?: number;
  windowMs?: number;
  waitMs?: number;
  /** Most usernames remembered at once; the least recently tried go first. */
  maxKeys?: number;
}

export class FailureLimit {
  private tries = new Map<string, number[]>();
  private readonly max: number;
  private readonly windowMs: number;
  private readonly waitMs: number;
  private readonly maxKeys: number;

  constructor(options: LimitOptions = {}) {
    this.max = options.max ?? 2;
    this.windowMs = options.windowMs ?? 10 * 60 * 1000;
    this.waitMs = options.waitMs ?? 30 * 1000;
    this.maxKeys = options.maxKeys ?? 10_000;
  }

  private recent(key: string, now: number): number[] {
    const list = (this.tries.get(key) ?? []).filter((t) => now - t < this.windowMs);
    if (list.length) this.tries.set(key, list);
    else this.tries.delete(key);
    return list;
  }

  /** Milliseconds this username must still wait before Jellyfin is asked; 0 = go ahead. */
  blocked(username: string, now = Date.now()): number {
    const list = this.recent(username.toLowerCase(), now);
    if (list.length < this.max) return 0;
    return Math.max(0, list[list.length - 1] + this.waitMs - now);
  }

  /** Count a try now, before asking Jellyfin (call right after `blocked`, with no await between). */
  attempt(username: string, now = Date.now()): void {
    const key = username.toLowerCase();
    const list = this.recent(key, now);
    list.push(now);
    this.tries.delete(key); // re-insert: Map order = least recently tried first
    this.tries.set(key, list);
    while (this.tries.size > this.maxKeys) {
      const oldest = this.tries.keys().next().value as string;
      this.tries.delete(oldest);
    }
  }

  /** Take back the try made at `at` (Jellyfin couldn't be asked, so it says nothing about the password). */
  forgive(username: string, at: number): void {
    const key = username.toLowerCase();
    const list = this.tries.get(key);
    if (!list) return;
    const i = list.lastIndexOf(at);
    if (i >= 0) list.splice(i, 1);
    if (!list.length) this.tries.delete(key);
  }

  succeed(username: string): void {
    this.tries.delete(username.toLowerCase());
  }
}
