"use client";

import { fmtInt, INDEX_TOTAL } from "@/lib/format";
import { IconMoon, IconPlus, IconSun, Mark } from "./icons";

export type Health = "checking" | "online" | "offline";

interface Props {
  health: Health;
  dark: boolean;
  onToggleTheme: () => void;
  onNewChat: (() => void) | null; // shown on small screens (no sidebar) while a conversation is open
}

export function TopBar({ health, dark, onToggleTheme, onNewChat }: Props) {
  return (
    <header className="flex h-12 items-center gap-3 border-b border-line bg-canvas px-4">
      <Mark className="text-fg" />
      <span className="text-[14px] font-semibold tracking-[-0.01em] text-fg">Groundwork</span>
      <span className="hidden text-faint sm:inline">/</span>
      <span className="hidden text-[13px] text-muted sm:inline">Knowledge search</span>

      <div className="ml-auto flex items-center gap-3">
        <a href="/results" className="text-[12.5px] font-medium text-muted hover:text-fg">
          Results
        </a>
        <span className="hidden font-mono text-[11px] text-faint md:inline">{fmtInt(INDEX_TOTAL)} documents</span>
        {onNewChat ? (
          <button
            type="button"
            onClick={onNewChat}
            className="inline-flex h-7 items-center gap-1.5 rounded-md border border-line-strong px-2 text-[12px] font-medium text-fg hover:bg-subtle lg:hidden"
          >
            <IconPlus width={13} height={13} /> New chat
          </button>
        ) : null}
        <span
          className="inline-flex items-center gap-1.5 rounded-md border border-line px-2 py-1 text-[11.5px] text-muted"
          title={health === "offline" ? "GET /api/health failed" : "GET /api/health"}
        >
          <span
            className={`size-1.5 rounded-full ${
              health === "online" ? "bg-ok" : health === "offline" ? "bg-danger" : "animate-pulse bg-faint"
            }`}
          />
          {health === "online" ? "API online" : health === "offline" ? "API offline" : "Connecting"}
        </span>
        <button
          type="button"
          onClick={onToggleTheme}
          className="inline-flex size-7 items-center justify-center rounded-md text-muted hover:bg-subtle hover:text-fg"
          aria-label={dark ? "Switch to light theme" : "Switch to dark theme"}
        >
          {dark ? <IconSun /> : <IconMoon />}
        </button>
      </div>
    </header>
  );
}
