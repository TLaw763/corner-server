/**
 * The dock (D-023, Clarence's layout): a glass bar fixed to the bottom of
 * the screen, one item per turned-on module with a panel, icon over label,
 * the current one lit with an accent line. On the home page and details pages.
 */
import type { DockItem } from "../core/deck";

export function Dock({ items, current }: { items: DockItem[]; current?: string }) {
  if (!items.length) return null;
  return (
    <div className="dock-bar">
      <nav className="dock" aria-label="Modules" data-testid="dock">
        {items.map((item) => (
          <a key={item.id} href={`/?m=${encodeURIComponent(item.id)}`} className="dock-item"
             aria-current={item.id === current ? "page" : undefined} data-dock={item.id}>
            <span className="dock-icon" aria-hidden="true">
              {item.icon ?? <span className="dock-letter">{item.name.charAt(0).toUpperCase()}</span>}
            </span>
            <span className="dock-label">{item.name}</span>
          </a>
        ))}
      </nav>
    </div>
  );
}
