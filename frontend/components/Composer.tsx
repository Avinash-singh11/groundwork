"use client";

import { forwardRef, useImperativeHandle, useRef, useState } from "react";
import { IconEnter, IconStop } from "./icons";

const MAX = 2000; // the API rejects longer questions (HTTP 422)

export interface ComposerHandle {
  focus: () => void;
}

interface Props {
  busy: boolean;
  followUp: boolean; // a conversation is open: the next question joins it
  onAsk: (question: string) => void;
  onStop: () => void;
}

export const Composer = forwardRef<ComposerHandle, Props>(function Composer({ busy, followUp, onAsk, onStop }, ref) {
  const [value, setValue] = useState("");
  const area = useRef<HTMLTextAreaElement>(null);
  useImperativeHandle(ref, () => ({ focus: () => area.current?.focus() }));

  const question = value.trim();
  const tooLong = value.length > MAX;

  const submit = () => {
    if (!question || tooLong || busy) return;
    onAsk(question);
    setValue("");
    if (area.current) area.current.style.height = "";
  };

  return (
    <div className="border-t border-line bg-canvas/90 px-6 pt-3 pb-4 backdrop-blur">
      <form
        className="mx-auto max-w-[720px] rounded-lg border border-line-strong bg-surface transition-colors focus-within:border-fg/40"
        onSubmit={(e) => {
          e.preventDefault();
          submit();
        }}
      >
        <label htmlFor="question" className="sr-only">
          Question
        </label>
        <textarea
          id="question"
          ref={area}
          rows={1}
          value={value}
          placeholder={
            followUp
              ? "Ask another question… name the customer, project or incident you mean"
              : "Ask about a project, incident, customer or decision…"
          }
          onChange={(e) => {
            setValue(e.target.value);
            e.target.style.height = "";
            e.target.style.height = `${Math.min(e.target.scrollHeight, 200)}px`;
          }}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
              e.preventDefault();
              submit();
            }
          }}
          className="block max-h-[200px] w-full resize-none bg-transparent px-3.5 pt-3 pb-1 text-[14.5px] leading-relaxed text-fg outline-none placeholder:text-faint"
        />
        <div className="flex items-center justify-between px-2 pb-2 pl-3.5">
          <span className={`font-mono text-[11px] ${tooLong ? "text-danger" : "hidden text-faint sm:inline"}`}>
            {tooLong ? `${value.length.toLocaleString("en-US")} / 2,000 characters` : "Enter to ask · Shift+Enter for a new line"}
          </span>
          {busy ? (
            <button
              type="button"
              onClick={onStop}
              className="ml-auto inline-flex h-7 items-center gap-1.5 rounded-md border border-line-strong px-2.5 text-[12.5px] font-medium text-fg hover:bg-subtle"
            >
              <IconStop width={13} height={13} /> Stop
            </button>
          ) : (
            <button
              type="submit"
              disabled={!question || tooLong}
              className="ml-auto inline-flex h-7 items-center gap-1.5 rounded-md bg-fg px-2.5 text-[12.5px] font-medium text-canvas hover:bg-fg/85 disabled:cursor-not-allowed disabled:opacity-35"
            >
              Ask <IconEnter width={13} height={13} />
            </button>
          )}
        </div>
      </form>
    </div>
  );
});
