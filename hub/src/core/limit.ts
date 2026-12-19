/**
 * Slows down password guessing (T-022). After `max` failed sign-ins for one
 * username within `windowMs`, that username waits `waitMs` after each further
 * failure. The same holds for all usernames together at `globalMax`, since
 * the hub can't see a client's real address (it has no proxy in front, and
 * X-Forwarded-For is whatever the client sends). Kept in memory: a restart
 * forgets it, which is fine at home.
 */

export interface LimitOptions {
  max?: number;
  globalMax?: number;
  windowMs?: number;
  waitMs?: number;
  /** Most usernames remembered at once; the oldest go first. */
  maxKeys?: number;
}

const ALL = "\u0000all";

export class FailureLimit {
  private fails = new Map<string, number[]>();
  private readonly max: number;
  private readonly globalMax: number;
  private readonly windowMs: number;
  private readonly waitMs: number;
  private readonly maxKeys: number;

  constructor(options: LimitOptions = {}) {
    this.max = options.max ?? 5;
    this.globalMax = options.globalMax ?? 50;
    this.windowMs = options.windowMs ?? 10 * 60 * 1000;
    this.waitMs = options.waitMs ?? 30 * 1000;
    this.maxKeys = options.maxKeys ?? 10_000;
  }

  private recent(key: string, now: number): number[] {
    const list = (this.fails.get(key) ?? []).filter((t) => now - t < this.windowMs);
    if (list.length) this.fails.set(key, list);
    else this.fails.delete(key);
    return list;
  }

  private waitFor(key: string, limit: number, now: number): number {
    const list = this.recent(key, now);
    if (list.length < limit) return 0;
    return Math.max(0, list[list.length - 1] + this.waitMs - now);
  }

  /** Milliseconds this username must still wait before Jellyfin is asked; 0 = go ahead. */
  blocked(username: string, now = Date.now()): number {
    return Math.max(this.waitFor(username.toLowerCase(), this.max, now), this.waitFor(ALL, this.globalMax, now));
  }

  fail(username: string, now = Date.now()): void {
    for (const key of [username.toLowerCase(), ALL]) {
      const list = this.recent(key, now);
      list.push(now);
      this.fails.delete(key); // re-insert: Map order = least recently failed first
      this.fails.set(key, list);
    }
    while (this.fails.size > this.maxKeys) {
      const oldest = [...this.fails.keys()].find((k) => k !== ALL);
      if (oldest === undefined) break;
      this.fails.delete(oldest);
    }
  }

  succeed(username: string): void {
    this.fails.delete(username.toLowerCase());
  }
}
