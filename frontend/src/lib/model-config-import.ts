/**
 * Model config JSON import (Aligned with AiRuntimeSettings)
 */

import type { AiRuntimeSettings } from "@/lib/api/types";

/** Importable fields (match form) */
export const AI_RUNTIME_SETTING_KEYS: (keyof AiRuntimeSettings)[] = [
  "embeddings_provider",
  "chat_provider",
  "openai_api_base",
  "openai_api_key",
  "openai_model",
  "openai_embeddings_model",
  "openai_embeddings_api_base",
  "openai_embeddings_api_key",
  "ollama_api_base",
  "ollama_embeddings_api_base",
  "ollama_model",
  "ollama_embeddings_model",
];

export function defaultAiRuntimeSettings(): AiRuntimeSettings {
  return {
    embeddings_provider: "openai",
    chat_provider: "openai",
    openai_api_base: "https://api.openai.com/v1",
    openai_api_key: "",
    openai_model: "gpt-4",
    openai_embeddings_model: "text-embedding-ada-002",
    openai_embeddings_api_base: "",
    openai_embeddings_api_key: "",
    ollama_api_base: "http://localhost:11434",
    ollama_embeddings_api_base: "",
    ollama_model: "deepseek-r1:7b",
    ollama_embeddings_model: "nomic-embed-text",
  };
}

/**
 * sample JSON for UI/download
 */
export const MODEL_CONFIG_JSON_EXAMPLE = `{
  "name": "My OpenAI configuration",
  "config": {
    "embeddings_provider": "openai",
    "chat_provider": "openai",
    "openai_api_base": "https://api.openai.com/v1",
    "openai_api_key": "sk-...",
    "openai_model": "gpt-4o-mini",
    "openai_embeddings_model": "text-embedding-3-small",
    "openai_embeddings_api_base": "",
    "openai_embeddings_api_key": "",
    "ollama_api_base": "http://localhost:11434",
    "ollama_embeddings_api_base": "",
    "ollama_model": "deepseek-r1:7b",
    "ollama_embeddings_model": "nomic-embed-text"
  }
}`;

function mergeRuntimeConfig(partial: Record<string, unknown>): AiRuntimeSettings {
  const base = defaultAiRuntimeSettings();
  const out = base as unknown as Record<string, string>;
  for (const key of AI_RUNTIME_SETTING_KEYS) {
    if (
      key in partial &&
      partial[key] !== undefined &&
      partial[key] !== null
    ) {
      const v = partial[key];
      out[key] = typeof v === "string" ? v : String(v);
    }
  }
  return base;
}

/**
 * Parse user-selected JSON file.
 * Two root shapes:
 * - `{ "name": "...", "config": { ...fields } }` (recommended)
 * - or a bare `config` object (updates form fields only, no name)
 */
export function importModelConfigFromJson(text: string): {
  name?: string;
  config: AiRuntimeSettings;
} {
  let parsed: unknown;
  try {
    parsed = JSON.parse(text);
  } catch {
    throw new Error("File content is not valid JSON");
  }
  if (parsed === null || typeof parsed !== "object") {
    throw new Error("JSON root must be an object");
  }
  const root = parsed as Record<string, unknown>;

  let name: string | undefined;
  if (typeof root.name === "string" && root.name.trim()) {
    name = root.name.trim();
  }

  let configSource: Record<string, unknown>;
  if (root.config && typeof root.config === "object" && root.config !== null) {
    configSource = root.config as Record<string, unknown>;
  } else {
    configSource = root;
  }

  const config = mergeRuntimeConfig(configSource);

  const prov = (k: string) => k === "openai" || k === "ollama";
  if (!prov(config.chat_provider)) {
    throw new Error(`chat_provider must be openai or ollama; got ${config.chat_provider}`);
  }
  if (!prov(config.embeddings_provider)) {
    throw new Error(
      `embeddings_provider must be openai or ollama; got ${config.embeddings_provider}`,
    );
  }

  return { name, config };
}
