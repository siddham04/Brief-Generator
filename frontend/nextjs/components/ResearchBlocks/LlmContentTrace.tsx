"use client";

import React, { useState } from "react";
import type { LlmContentTraceEntry } from "../../types/data";

interface LlmContentTraceProps {
  llm_content_trace: LlmContentTraceEntry[];
}

function TraceCard({ entry, index }: { entry: LlmContentTraceEntry; index: number }) {
  const [expanded, setExpanded] = useState(false);
  const hasSources = entry.sources && entry.sources.length > 0;

  return (
    <div className="rounded-lg border border-gray-700/40 bg-gray-800/30 p-3 mb-2">
      <button
        type="button"
        onClick={() => setExpanded((e) => !e)}
        className="w-full flex flex-wrap items-center gap-2 text-left"
      >
        <span className="font-medium text-white text-sm">{entry.step}</span>
        {(entry.query || entry.sub_query) && (
          <span className="text-xs text-gray-400 truncate max-w-[50%]" title={entry.query || entry.sub_query}>
            {entry.query || entry.sub_query}
          </span>
        )}
        <span className="text-xs text-gray-500">{entry.content_length} chars</span>
        <span className="ml-auto text-gray-500">{expanded ? "▼" : "▶"}</span>
      </button>
      {expanded && (
        <div className="mt-2 pt-2 border-t border-gray-700/40 space-y-2 text-sm">
          <p className="text-gray-400 font-medium">How collected:</p>
          <p className="text-gray-300">{entry.how_collected}</p>
          <p className="text-gray-400 font-medium mt-1">Content preview:</p>
          <pre className="text-xs text-gray-400 whitespace-pre-wrap break-words bg-gray-900/50 p-2 rounded max-h-32 overflow-y-auto">
            {entry.content_preview || "(empty)"}
          </pre>
          {hasSources && (
            <>
              <p className="text-gray-400 font-medium mt-1">Sources ({entry.sources.length}):</p>
              <ul className="space-y-1">
                {entry.sources.slice(0, 10).map((s, i) => (
                  <li key={i}>
                    {s.url ? (
                      <a
                        href={s.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="text-teal-300 hover:underline truncate block"
                      >
                        {s.title || s.url}
                      </a>
                    ) : (
                      <span className="text-gray-500">{s.title || "—"}</span>
                    )}
                  </li>
                ))}
                {entry.sources.length > 10 && (
                  <li className="text-gray-500">+{entry.sources.length - 10} more</li>
                )}
              </ul>
            </>
          )}
        </div>
      )}
    </div>
  );
}

export default function LlmContentTrace({ llm_content_trace }: LlmContentTraceProps) {
  const [collapsed, setCollapsed] = useState(false);
  if (!llm_content_trace || llm_content_trace.length === 0) return null;

  return (
    <div className="container h-auto w-full shrink-0 rounded-lg border border-solid border-gray-700/40 bg-black/30 backdrop-blur-md shadow-lg p-5 mt-5">
      <button
        type="button"
        onClick={() => setCollapsed((c) => !c)}
        className="flex items-start gap-4 pb-3 lg:pb-3.5 w-full text-left"
      >
        <img src="/img/chat-check.svg" alt="trace" width={24} height={24} className="shrink-0" />
        <h3 className="text-base font-bold uppercase leading-[152.5%] text-white">
          Content passed to LLM (trace)
        </h3>
        <span className="ml-auto text-gray-500 text-sm">
          {llm_content_trace.length} step{llm_content_trace.length !== 1 ? "s" : ""}
        </span>
        <span className="text-gray-500">{collapsed ? "▶" : "▼"}</span>
      </button>
      {!collapsed && (
        <p className="text-xs text-gray-400 mb-3">
          What content was sent to the model and how it was collected (sources and method).
        </p>
      )}
      {!collapsed && (
        <div className="overflow-y-auto max-h-[450px] scrollbar-thin scrollbar-thumb-gray-600 scrollbar-track-gray-300/10">
          {llm_content_trace.map((entry, i) => (
            <TraceCard key={i} entry={entry} index={i} />
          ))}
        </div>
      )}
    </div>
  );
}
