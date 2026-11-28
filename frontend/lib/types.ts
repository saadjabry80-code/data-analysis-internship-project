// Shapes returned by the FastAPI backend (see backend/app/services/analytics_service.py).

export interface Meta {
  countries: { code: string; name: string; iso3: string | null; snapshots: number; videos: number }[];
  categories: { name: string; videos: number }[];
  sources: { source_type: string; snapshots: number; videos: number; first_date: string; last_date: string }[];
  date_range: { start: string | null; end: string | null };
  last_updated: string | null;
  sentiment_model: string | null;
  has_demo_data: boolean;
  empty: boolean;
}

export interface Base {
  filters: Record<string, unknown>;
  date_range: { start: string | null; end: string | null; days: number };
  sample: { videos: number; video_country: number; snapshots: number };
  sources: string[];
  empty?: boolean;
}

export interface VideoRow {
  video_id: string;
  title: string;
  channel_title: string | null;
  country?: string;
  countries?: string[];
  category_name: string | null;
  views: number;
  likes: number | null;
  comments: number | null;
  engagement_rate: number | null;
  published_at?: string | null;
  first_trending?: string | null;
  last_trending?: string | null;
  trending_days?: number;
  sentiment_label: string | null;
  thumbnail_url: string | null;
  source_type?: string;
}

export interface CategoryRow {
  category_name: string;
  videos: number;
  entries: number;
  total_views: number;
  avg_views: number;
  median_views: number | null;
  avg_likes: number;
  avg_comments: number;
  avg_engagement: number | null;
  median_engagement: number | null;
  avg_trending_days: number | null;
  share_of_entries: number;
  rank_avg_views: number;
}

export interface Overview extends Base {
  kpis: {
    total_videos: number; snapshots: number; total_views: number; avg_views: number; median_views: number;
    avg_likes: number; avg_comments: number; avg_engagement_rate: number; median_engagement_rate: number;
    countries: number; categories: number; avg_observed_trending_days: number | null;
  };
  trending_over_time: { date: string; videos: number; videos_7d: number; snapshots: number; avg_views: number }[];
  categories: CategoryRow[];
  sentiment: { label: string; count: number; share: number }[];
  views_by_country: { country: string; name: string; iso3: string | null; videos: number; total_views: number;
    median_views: number; avg_engagement: number }[];
  top_videos: VideoRow[];
  engagement_by_category: { category_name: string; avg_engagement: number; median_engagement: number; entries: number }[];
  publish_heatmap: Heatmap;
  views_histogram: { scale: string; bins: { from: number; to: number; count: number }[] };
}

export interface Heatmap { tz: string; weekdays: string[]; hours?: number[]; z: number[][]; n: number }

export interface Insight {
  kind: string; title: string; text: string; sample_size: number;
  date_range: { start: string | null; end: string | null };
  metric: string; value: unknown; caveat: string; confidence: "high" | "medium" | "low";
}

export interface RegionRow {
  country: string; name: string; iso3: string | null; videos: number; snapshots: number; collection_days: number;
  videos_per_collection_day: number; avg_views: number; median_views: number; total_views: number;
  avg_engagement: number; median_engagement: number; top_category: string | null; top_category_share: number | null;
  positive_share: number; neutral_share: number; negative_share: number; avg_duration_seconds: number | null;
  peak_publish_hour_utc: number | null; avg_observed_days: number | null; top_keywords: string[];
}

export interface Term { term: string; count: number; share?: number }

export interface ImportRow {
  id: number; filename: string; source_type: string; status: string; rows_in: number | null;
  rows_retained: number | null; rows_removed: number | null; rows_modified: number | null;
  removed_by_reason: Record<string, number>; error: string | null; created_at: string; finished_at: string | null;
  column_mapping: Record<string, string>;
}
