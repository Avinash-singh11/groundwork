// Small stroke icons drawn inline (no icon library): 16px grid, 1.5px stroke, inherit the text colour.
import type { SVGProps } from "react";

type P = SVGProps<SVGSVGElement>;
const base = {
  width: 16,
  height: 16,
  viewBox: "0 0 16 16",
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 1.5,
  strokeLinecap: "round" as const,
  strokeLinejoin: "round" as const,
  "aria-hidden": true,
};

export const IconPlus = (p: P) => (
  <svg {...base} {...p}>
    <path d="M8 3.5v9M3.5 8h9" />
  </svg>
);
export const IconArrowUpRight = (p: P) => (
  <svg {...base} {...p}>
    <path d="M5.5 10.5l5-5M6 5.5h4.5V10" />
  </svg>
);
export const IconCheck = (p: P) => (
  <svg {...base} {...p}>
    <path d="M3.5 8.5l3 3 6-7" />
  </svg>
);
export const IconCopy = (p: P) => (
  <svg {...base} {...p}>
    <rect x="5.5" y="5.5" width="7" height="7" rx="1.5" />
    <path d="M3.5 10V4.5a1 1 0 0 1 1-1H10" />
  </svg>
);
export const IconSun = (p: P) => (
  <svg {...base} {...p}>
    <circle cx="8" cy="8" r="2.75" />
    <path d="M8 1.75v1.5M8 12.75v1.5M1.75 8h1.5M12.75 8h1.5M3.6 3.6l1.05 1.05M11.35 11.35l1.05 1.05M3.6 12.4l1.05-1.05M11.35 4.65l1.05-1.05" />
  </svg>
);
export const IconMoon = (p: P) => (
  <svg {...base} {...p}>
    <path d="M13 9.5A5.5 5.5 0 0 1 6.5 3a5.5 5.5 0 1 0 6.5 6.5z" />
  </svg>
);
export const IconStop = (p: P) => (
  <svg {...base} {...p}>
    <rect x="4.5" y="4.5" width="7" height="7" rx="1" fill="currentColor" stroke="none" />
  </svg>
);
export const IconEnter = (p: P) => (
  <svg {...base} {...p}>
    <path d="M12.5 3.5v4.5a1.5 1.5 0 0 1-1.5 1.5H4M6.5 7L4 9.5 6.5 12" />
  </svg>
);
export const IconAlert = (p: P) => (
  <svg {...base} {...p}>
    <path d="M8 5.5v3M8 10.75v.01" />
    <path d="M7.13 2.5L1.9 11.75A1 1 0 0 0 2.77 13.25h10.46a1 1 0 0 0 .87-1.5L8.87 2.5a1 1 0 0 0-1.74 0z" />
  </svg>
);

/** The product mark: a document resting on a ground line. */
export const Mark = (p: P) => (
  <svg width="18" height="18" viewBox="0 0 18 18" fill="none" aria-hidden {...p}>
    <rect x="3.5" y="1.75" width="11" height="11.5" rx="1.75" stroke="currentColor" strokeWidth="1.5" />
    <path d="M6.5 5.5h5M6.5 8.25h3" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
    <path d="M1.75 16.25h14.5" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" />
  </svg>
);
