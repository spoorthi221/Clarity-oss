import { apiRequest } from "@/src/api/client";

export type MarketIndex = {
  id: string;
  name: string;
  value: number;
  change: number;
  changePercent: number;
};

export type MarketStock = {
  id: string;
  ticker: string;
  name: string;
  price: number;
  change: number;
  changePercent: number;
  sparklineData: { value: number }[];
  isFavorite: boolean;
};

export type MarketListResponse = {
  indices: MarketIndex[];
  stocks: MarketStock[];
  timestamp: string;
};

export async function fetchMarketList(): Promise<MarketListResponse> {
  return apiRequest<MarketListResponse>("/api/market/list");
}

export type MorningBriefResponse = {
  title?: string;
  date?: string;
  market_status?: string;
  executive_summary?: string;
  quick_take?: string;
  market_story?: string;
  so_what_today?: string;
  one_thing_to_watch?: string;
  market_bias?: { direction: string; reasoning: string };
  key_drivers?: string[];
  risk_factors?: string[];
  tactical_plan?: string[];
  disclaimer?: string;
  sections?: Record<
    string,
    {
      section?: string;
      data?: Record<string, unknown>;
      interpretation_guide?: string;
      last_updated?: string;
    }
  >;
  generated_at?: string;
};

export type BriefMarket = {
  price: number;
  change_pct: number;
  direction: string;
};

export type SectorItem = {
  name: string;
  change_percent: number;
};

export type HeadlineItem = {
  title: string;
  source?: string;
  link?: string;
  published?: string;
};

export async function fetchMorningBrief(): Promise<MorningBriefResponse> {
  return apiRequest<MorningBriefResponse>("/api/brief/", { timeoutMs: 90_000 });
}
