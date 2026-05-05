import React, { useMemo, useState } from 'react';
import stories from '@site/src/data/userStories.json';
import { EmptyState } from '@site/src/components/ui';
import styles from './styles.module.css';

interface Story {
  id: string;
  source: string;
  author: string;
  url: string;
  date: string;
  category: string;
  headline: string;
  quote: string;
  size: 'sm' | 'md' | 'lg';
}

const allStories = stories as Story[];

const CATEGORIES: Record<
  string,
  { label: string; solid: string; soft: string; strip: string }
> = {
  'dev-workflow': {
    label: 'Dev Workflow',
    solid: '#3B82F6',
    soft: 'rgba(59, 130, 246, 0.14)',
    strip: 'linear-gradient(90deg, #1D4ED8, #3B82F6, #0EA5E9)',
  },
  'personal-assistant': {
    label: 'Personal Assistant',
    solid: '#10B981',
    soft: 'rgba(16, 185, 129, 0.14)',
    strip: 'linear-gradient(90deg, #059669, #10B981, #34D399)',
  },
  'content-creation': {
    label: 'Content Creation',
    solid: '#EC4899',
    soft: 'rgba(236, 72, 153, 0.14)',
    strip: 'linear-gradient(90deg, #DB2777, #EC4899, #F472B6)',
  },
  'business-ops': {
    label: 'Business Ops',
    solid: '#F59E0B',
    soft: 'rgba(245, 158, 11, 0.14)',
    strip: 'linear-gradient(90deg, #D97706, #F59E0B, #FCD34D)',
  },
  trading: {
    label: 'Trading & Markets',
    solid: '#EAB308',
    soft: 'rgba(234, 179, 8, 0.16)',
    strip: 'linear-gradient(90deg, #CA8A04, #EAB308, #FDE047)',
  },
  research: {
    label: 'Research',
    solid: '#8B5CF6',
    soft: 'rgba(139, 92, 246, 0.14)',
    strip: 'linear-gradient(90deg, #7C3AED, #8B5CF6, #A78BFA)',
  },
  creative: {
    label: 'Creative',
    solid: '#EF4444',
    soft: 'rgba(239, 68, 68, 0.14)',
    strip: 'linear-gradient(90deg, #DC2626, #EF4444, #FCA5A5)',
  },
  marketing: {
    label: 'Marketing',
    solid: '#D946EF',
    soft: 'rgba(217, 70, 239, 0.14)',
    strip: 'linear-gradient(90deg, #C026D3, #D946EF, #F0ABFC)',
  },
  integrations: {
    label: 'Integrations',
    solid: '#0EA5E9',
    soft: 'rgba(14, 165, 233, 0.14)',
    strip: 'linear-gradient(90deg, #0284C7, #0EA5E9, #38BDF8)',
  },
  enterprise: {
    label: 'Enterprise',
    solid: '#64748B',
    soft: 'rgba(100, 116, 139, 0.16)',
    strip: 'linear-gradient(90deg, #475569, #64748B, #94A3B8)',
  },
  messaging: {
    label: 'Messaging',
    solid: '#06B6D4',
    soft: 'rgba(6, 182, 212, 0.14)',
    strip: 'linear-gradient(90deg, #0891B2, #06B6D4, #22D3EE)',
  },
  privacy: {
    label: 'Privacy & Self-Hosted',
    solid: '#22C55E',
    soft: 'rgba(34, 197, 94, 0.14)',
    strip: 'linear-gradient(90deg, #16A34A, #22C55E, #86EFAC)',
  },
  'cost-optimization': {
    label: 'Cost Optimization',
    solid: '#F97316',
    soft: 'rgba(249, 115, 22, 0.14)',
    strip: 'linear-gradient(90deg, #EA580C, #F97316, #FDBA74)',
  },
  meta: {
    label: 'Meta & Ecosystem',
    solid: '#A855F7',
    soft: 'rgba(168, 85, 247, 0.14)',
    strip: 'linear-gradient(90deg, #9333EA, #A855F7, #D8B4FE)',
  },
  general: {
    label: 'General',
    solid: '#6B7280',
    soft: 'rgba(107, 114, 128, 0.14)',
    strip: 'linear-gradient(90deg, #4B5563, #6B7280, #9CA3AF)',
  },
};

const SOURCE_LABELS: Record<string, string> = {
  x: 'X · Twitter',
  hn: 'Hacker News',
  reddit: 'Reddit',
  github: 'GitHub',
  youtube: 'YouTube',
  blog: 'Blog',
  podcast: 'Podcast',
  linkedin: 'LinkedIn',
  gist: 'GitHub Gist',
  producthunt: 'Product Hunt',
};

function sourceColor(source: string): string {
  switch (source) {
    case 'x': return '#1D9BF0';
    case 'hn': return '#FF6600';
    case 'reddit': return '#FF4500';
    case 'github': return '#8B949E';
    case 'youtube': return '#FF0033';
    case 'blog': return '#A78BFA';
    case 'podcast': return '#8B5CF6';
    case 'linkedin': return '#0A66C2';
    case 'gist': return '#8B949E';
    case 'producthunt': return '#DA552F';
    default: return '#64748B';
  }
}

export default function UserStoriesCollage(): JSX.Element {
  const [activeCategory, setActiveCategory] = useState<string>('all');
  const [activeSource, setActiveSource] = useState<string>('all');

  const categoryCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    allStories.forEach((s) => {
      counts[s.category] = (counts[s.category] || 0) + 1;
    });
    return counts;
  }, []);

  const sourceCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    allStories.forEach((s) => {
      counts[s.source] = (counts[s.source] || 0) + 1;
    });
    return counts;
  }, []);

  const visible = useMemo(() => {
    return allStories.filter((s) => {
      const catOk = activeCategory === 'all' || s.category === activeCategory;
      const srcOk = activeSource === 'all' || s.source === activeSource;
      return catOk && srcOk;
    });
  }, [activeCategory, activeSource]);

  return (
    <div className={styles.wrap}>
      <div className={styles.hero}>
        <h1>User Stories</h1>
        <p>
          Real-world experiences from the Hermes community — curated from social
          media, forums, blogs, and direct submissions.
        </p>
        <div className={styles.meta}>
          <span>
            <strong>{allStories.length}</strong> stories
          </span>
          <span>
            <strong>{Object.keys(categoryCounts).length}</strong> categories
          </span>
          <span>
            <strong>{Object.keys(sourceCounts).length}</strong> sources
          </span>
        </div>
      </div>

      {/* Category filters */}
      <div className={styles.filters}>
        <button
          type="button"
          className={`${styles.filterBtn} ${activeCategory === 'all' ? styles.filterActive : ''}`}
          onClick={() => setActiveCategory('all')}
        >
          All
          <span className={styles.filterCount}>{allStories.length}</span>
        </button>
        {Object.entries(CATEGORIES)
          .filter(([key]) => categoryCounts[key])
          .map(([key, meta]) => (
            <button
              key={key}
              type="button"
              className={`${styles.filterBtn} ${activeCategory === key ? styles.filterActive : ''}`}
              onClick={() => setActiveCategory(key)}
              style={
                activeCategory === key
                  ? { background: meta.solid, borderColor: meta.solid, color: '#FFFFFF' }
                  : undefined
              }
            >
              {meta.label}
              <span className={styles.filterCount}>{categoryCounts[key]}</span>
            </button>
          ))}
      </div>

      {/* Source filters */}
      <div className={styles.filters} style={{ marginTop: '-0.75rem' }}>
        <button
          type="button"
          className={`${styles.filterBtn} ${activeSource === 'all' ? styles.filterActive : ''}`}
          onClick={() => setActiveSource('all')}
          style={{ fontSize: '0.72rem' }}
        >
          All sources
        </button>
        {Object.entries(SOURCE_LABELS)
          .filter(([key]) => sourceCounts[key])
          .map(([key, label]) => (
            <button
              key={key}
              type="button"
              className={`${styles.filterBtn} ${activeSource === key ? styles.filterActive : ''}`}
              onClick={() => setActiveSource(key)}
              style={{
                fontSize: '0.72rem',
                ...(activeSource === key
                  ? { background: sourceColor(key), borderColor: sourceColor(key), color: '#fff' }
                  : {}),
              }}
            >
              {label}
              <span className={styles.filterCount}>{sourceCounts[key]}</span>
            </button>
          ))}
      </div>

      {/* Collage grid */}
      {visible.length === 0 ? (
        <EmptyState
          title="No stories match that filter."
          action={{
            label: "Reset filters",
            onClick: () => {
              setActiveCategory('all');
              setActiveSource('all');
            },
          }}
        />
      ) : (
        <div className={styles.grid}>
          {visible.map((s) => {
            const cat = CATEGORIES[s.category] ?? CATEGORIES.general;
            const sizeClass =
              s.size === 'lg' ? styles.tileLg : s.size === 'sm' ? styles.tileSm : styles.tileMd;
            const srcColor = sourceColor(s.source);
            return (
              <a
                key={s.id}
                className={`${styles.tile} ${sizeClass}`}
                href={s.url}
                target="_blank"
                rel="noopener noreferrer"
                style={
                  {
                    '--tile-accent': cat.strip,
                    '--tile-accent-solid': cat.solid,
                    '--tile-accent-soft': cat.soft,
                  } as React.CSSProperties
                }
              >
                <div className={styles.badgeRow}>
                  <span className={styles.sourceBadge}>
                    <span className={styles.sourceIcon} style={{ background: srcColor }} />
                    {SOURCE_LABELS[s.source] ?? s.source}
                  </span>
                  <span className={styles.catTag}>{cat.label}</span>
                </div>
                <h3 className={styles.headline}>{s.headline}</h3>
                <p className={styles.quote}>&ldquo;{s.quote}&rdquo;</p>
                <span className={styles.author}>
                  {s.author}
                  {s.date ? <> &middot; {s.date}</> : null}
                </span>
                <span className={styles.external} aria-hidden="true">↗</span>
              </a>
            );
          })}
        </div>
      )}

      <div className={styles.footer}>
        Built something with Hermes?{' '}
        <a
          href="https://github.com/Z43L/zeus-agent/edit/maizeus/website/src/data/userStories.json"
          target="_blank"
          rel="noopener noreferrer"
        >
          Add your story to this page
        </a>{' '}
        by editing <code>userStories.json</code>, or post it in the{' '}
        <a href="https://discord.gg/NousResearch" target="_blank" rel="noopener noreferrer">
          Nous Research Discord
        </a>{' '}
        and we&apos;ll pick it up.
      </div>
    </div>
  );
}
