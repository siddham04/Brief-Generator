"use client";

import React, { useState } from "react";
import type { QuerySearchStorageEntry } from "../../types/data";

interface QuerySearchStorageProps {
  query_search_storage: QuerySearchStorageEntry[];
}

function EntryCard({ entry, index }: { entry: QuerySearchStorageEntry; index: number }) {
  const [expanded, setExpanded] = useState(false);
  const hasResults = entry.results && entry.results.length > 0;

  return (
    <div className="rounded-lg border border-gray-700/40 bg-gray-800/30 p-3 mb-2">
      <button
        type="button"
        onClick={() => setExpanded((e) => !e)}
        className="w-full flex flex-wrap items-center gap-2 text-left"
      >
        <span className="font-medium text-white truncate max-w-[60%]" title={entry.query}>
          {entry.query}
        </span>
        <span
          className={`text-xs px-2 py-0.5 rounded ${
            entry.is_main_query ? "bg-amber-500/20 text-amber-300" : "bg-teal-500/20 text-teal-300"
          }`}
        >
          {entry.is_main_query ? "Main query" : "Subquery"}
        </span>
        <span className="text-xs text-gray-400">{entry.retriever}</span>
        <span className="text-xs text-gray-500">{entry.result_count} results</span>
        {hasResults && (
          <span className="ml-auto text-gray-500">{expanded ? "▼" : "▶"}</span>
        )}
      </button>
      {expanded && hasResults && (
        <ul className="mt-2 pl-2 space-y-1.5 border-t border-gray-700/40 pt-2">
          {entry.results.slice(0, 15).map((r, i) => (
            <li key={i} className="text-sm">
              {r.href ? (
                <a
                  href={r.href}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-teal-300 hover:underline block truncate"
                >
                  {r.title || r.href}
                </a>
              ) : (
                <span className="text-gray-400">{r.title || "No title"}</span>
              )}
              {r.body && (
                <p className="text-gray-500 text-xs mt-0.5 line-clamp-2">{r.body}</p>
              )}
            </li>
          ))}
          {entry.results.length > 15 && (
            <li className="text-xs text-gray-500">+{entry.results.length - 15} more</li>
          )}
        </ul>
      )}
    </div>
  );
}

export default function QuerySearchStorage({ query_search_storage }: QuerySearchStorageProps) {
  const [collapsed, setCollapsed] = useState(false);
  if (!query_search_storage || query_search_storage.length === 0) return null;

  const mainQuery = query_search_storage.find((e) => e.is_main_query);
  const subqueries = query_search_storage.filter((e) => !e.is_main_query);

  return (
    <div className="container h-auto w-full shrink-0 rounded-lg border border-solid border-gray-700/40 bg-black/30 backdrop-blur-md shadow-lg p-5 mt-5">
      <button
        type="button"
        onClick={() => setCollapsed((c) => !c)}
        className="flex items-start gap-4 pb-3 lg:pb-3.5 w-full text-left"
      >
        <img src="/img/chat-check.svg" alt="queries" width={24} height={24} className="shrink-0" />
        <h3 className="text-base font-bold uppercase leading-[152.5%] text-white">
          Query & search storage
        </h3>
        <span className="ml-auto text-gray-500 text-sm">
          {query_search_storage.length} search run{query_search_storage.length !== 1 ? "s" : ""}
        </span>
        <span className="text-gray-500">{collapsed ? "▶" : "▼"}</span>
      </button>
      {!collapsed && (
        <div className="overflow-y-auto max-h-[400px] scrollbar-thin scrollbar-thumb-gray-600 scrollbar-track-gray-300/10">
          {mainQuery && (
            <div className="mb-3">
              <p className="text-xs font-semibold text-gray-400 uppercase mb-1">Main query</p>
              <EntryCard entry={mainQuery} index={0} />
            </div>
          )}
          {subqueries.length > 0 && (
            <div>
              <p className="text-xs font-semibold text-gray-400 uppercase mb-1">
                Subqueries ({subqueries.length})
              </p>
              {subqueries.map((entry, i) => (
                <EntryCard key={i} entry={entry} index={i} />
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
