/** Send a change to the hub's admin API; the answer, or why there wasn't one. */
export async function send<T = { problems?: string[] }>(method: string, url: string, body?: unknown): Promise<{ ok: boolean; data: Partial<T> & { error?: string } }> {
  const res = await fetch(url, {
    method,
    headers: body === undefined ? {} : { "content-type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  let data: Partial<T> & { error?: string } = {};
  try {
    data = await res.json();
  } catch {
    data = { error: `The hub answered ${res.status}.` } as typeof data;
  }
  return { ok: res.ok, data };
}
