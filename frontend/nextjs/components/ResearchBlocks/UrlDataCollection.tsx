"use client";

import React, { useState } from "react";
import type { UrlDataCollectionEntry } from "../../types/data";

interface UrlDataCollectionProps {
  url_data_collection: UrlDataCollectionEntry[];
}

function UrlEntryCard({ entry, index }: { entry: UrlDataCollectionEntry; index: number }) {
  const [expanded, setExpanded] = useState(false);

  return (
    <div className="rounded-lg border border-gray-700/40 bg-gray-800/30 p-3 mb-2">
      <button
        type="button"
        onClick={() => setExpanded((e) => !e)}
        className="w-full flex flex-wrap items-center gap-2 text-left"
      >
        {entry.url ? (
          <a
            href={entry.url}
            target="_blank"
            rel="noopener noreferrer"
            onClick={(e) => e.stopPropagation()}
            className="font-medium text-teal-300 hover:underline truncate max-w-[70%]"
            title={entry.url}
          >
            {entry.title || (entry.url ? new URL(entry.url).hostname : "") || entry.url}
          </a>
        ) : (
          <span className="font-medium text-gray-400 truncate max-w-[70%]">{entry.title || "No URL"}</span>
        )}
        <span className="text-xs px-2 py-0.5 rounded bg-gray-600/50 text-gray-300">{entry.step}</span>
        <span className="text-xs text-gray-500">{entry.content_length} chars</span>
        <span className="text-xs text-gray-500 truncate max-w-[40%]" title={entry.collected_for_query}>
          for: {entry.collected_for_query}
        </span>
        <span className="ml-auto text-gray-500">{expanded ? "▼" : "▶"}</span>
      </button>
      {expanded && (
        <div className="mt-2 pt-2 border-t border-gray-700/40 text-sm">
          {entry.url && (
            <p className="text-gray-500 text-xs mb-1">
              <a href={entry.url} target="_blank" rel="noopener noreferrer" className="text-teal-300 hover:underline break-all">
                {entry.url}
              </a>
            </p>
          )}
          <p className="text-gray-400 font-medium mb-1">Content preview (from this URL):</p>
          <pre className="text-xs text-gray-400 whitespace-pre-wrap break-words bg-gray-900/50 p-2 rounded max-h-40 overflow-y-auto">
            {entry.content_preview || "(no content)"}
          </pre>
        </div>
      )}
    </div>
  );
}

export default function UrlDataCollection({ url_data_collection }: UrlDataCollectionProps) {
  const [collapsed, setCollapsed] = useState(false);
  if (!url_data_collection || url_data_collection.length === 0) return null;

  const byStep = url_data_collection.reduce((acc, e) => {
    const s = e.step || "other";
    if (!acc[s]) acc[s] = [];
    acc[s].push(e);
    return acc;
  }, {} as Record<string, UrlDataCollectionEntry[]>);

  return (
    <div className="container h-auto w-full shrink-0 rounded-lg border border-solid border-gray-700/40 bg-black/30 backdrop-blur-md shadow-lg p-5 mt-5">
      <button
        type="button"
        onClick={() => setCollapsed((c) => !c)}
        className="flex items-start gap-4 pb-3 lg:pb-3.5 w-full text-left"
      >
        <img src="/img/chat-check.svg" alt="URLs" width={24} height={24} className="shrink-0" />
        <h3 className="text-base font-bold uppercase leading-[152.5%] text-white">
          Data collected from URLs
        </h3>
        <span className="ml-auto text-gray-500 text-sm">
          {url_data_collection.length} URL{url_data_collection.length !== 1 ? "s" : ""} scraped
        </span>
        <span className="text-gray-500">{collapsed ? "▶" : "▼"}</span>
      </button>
      {!collapsed && (
        <p className="text-xs text-gray-400 mb-3">
          Which URLs were scraped and what content was collected from each (preview and length).
        </p>
      )}
      {!collapsed && (
        <div className="overflow-y-auto max-h-[500px] scrollbar-thin scrollbar-thumb-gray-600 scrollbar-track-gray-300/10">
          {Object.entries(byStep).map(([step, entries]) => (
            <div key={step} className="mb-4">
              <p className="text-xs font-semibold text-gray-400 uppercase mb-1">{step} ({entries.length})</p>
              {entries.map((entry, i) => (
                <UrlEntryCard key={`${entry.url}-${i}`} entry={entry} index={i} />
              ))}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
