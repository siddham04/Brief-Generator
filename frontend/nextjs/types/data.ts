export interface BaseData {
  type: string;
}

export interface BasicData extends BaseData {
  type: 'basic';
  content: string;
}

export interface LanggraphButtonData extends BaseData {
  type: 'langgraphButton';
  link: string;
}

export interface DifferencesData extends BaseData {
  type: 'differences';
  content: string;
  output: string;
}

export interface QuestionData extends BaseData {
  type: 'question';
  content: string;
}

export interface ChatData extends BaseData {
  type: 'chat';
  content: string;
  metadata?: any; // For storing search results and other contextual information
}

export interface QuerySearchStorageEntry {
  query: string;
  retriever: string;
  is_main_query: boolean;
  result_count: number;
  results: Array<{ title?: string; href?: string; body?: string }>;
}

export interface QuerySearchStorageData extends BaseData {
  type: 'query_search_storage';
  query_search_storage: QuerySearchStorageEntry[];
}

export interface LlmContentTraceEntry {
  step: string;
  query?: string;
  sub_query?: string;
  content_preview: string;
  content_length: number;
  how_collected: string;
  sources: Array<{ url: string; title?: string }>;
}

export interface LlmContentTraceData extends BaseData {
  type: 'llm_content_trace';
  llm_content_trace: LlmContentTraceEntry[];
}

export interface UrlDataCollectionEntry {
  url: string;
  title?: string;
  content_preview: string;
  content_length: number;
  step: string;
  collected_for_query: string;
}

export interface UrlDataCollectionData extends BaseData {
  type: 'url_data_collection';
  url_data_collection: UrlDataCollectionEntry[];
}

export type Data = BasicData | LanggraphButtonData | DifferencesData | QuestionData | ChatData | QuerySearchStorageData | LlmContentTraceData | UrlDataCollectionData;

export interface MCPConfig {
  name: string;
  command: string;
  args: string[];
  env: Record<string, string>;
}

export interface ChatBoxSettings {
  report_type: string;
  report_source: string;
  tone: string;
  domains: string[];
  defaultReportType: string;
  layoutType: string;
  mcp_enabled: boolean;
  mcp_configs: MCPConfig[];
  mcp_strategy?: string;
}

export interface Domain {
  value: string;
}

export interface ChatMessage {
  role: "user" | "assistant" | "system";
  content: string;
  timestamp?: number;
  metadata?: any; // For storing search results and other contextual information
}

export interface ResearchHistoryItem {
  id: string;
  question: string;
  answer: string;
  timestamp: number;
  orderedData: Data[];
  chatMessages?: ChatMessage[];
} 