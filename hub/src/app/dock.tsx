/** The dock (D-023): one item per turned-on module with a panel; on the home page and the details pages. */
import type { DockItem } from "../core/deck";

export function Dock({ items, current }: { items: DockItem[]; current?: string }) {
  if (!items.length) return null;
  return (
    <nav className="dock" aria-label="Modules" data-testid="dock">
      {items.map((item) => (
        <a key={item.id} href={`/?m=${encodeURIComponent(item.id)}`} className="dock-item"
           aria-current={item.id === current ? "page" : undefined} data-dock={item.id}>
          <span className="dock-mark" aria-hidden="true">{item.name.charAt(0).toUpperCase()}</span>
          <span>{item.name}</span>
        </a>
      ))}
    </nav>
  );
}
