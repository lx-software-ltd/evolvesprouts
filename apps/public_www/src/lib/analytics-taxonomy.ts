import type analyticsTaxonomy from '@/lib/analytics-taxonomy.json';

export type AnalyticsEventName = keyof typeof analyticsTaxonomy.events;
