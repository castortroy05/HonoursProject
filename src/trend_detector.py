"""
Trend detection module for identifying viral and trending topics.
Analyzes multiple sources and scores trends by relevance to the niche.
"""

import logging
import requests
from typing import List, Dict, Optional
from datetime import datetime, timedelta
import hashlib
import re

logger = logging.getLogger(__name__)


class TrendDetector:
    """Detects and analyzes trending topics across multiple platforms."""

    def __init__(self, config: Dict, database):
        self.config = config
        self.db = database
        self.niche_keywords = config['niche']['keywords']
        self.relevance_threshold = config['trends']['relevance_threshold']
        self.recency_hours = config['trends']['recency_hours']
        self.min_volume = config['trends']['min_volume']

    def detect_trends(self) -> List[Dict]:
        """
        Detect trends from configured sources.
        Returns list of relevant trends sorted by score.
        """
        all_trends = []
        sources = self.config['trends']['sources']

        if 'twitter' in sources:
            twitter_trends = self._get_twitter_trends()
            all_trends.extend(twitter_trends)

        if 'instagram_explore' in sources:
            ig_trends = self._get_instagram_trends()
            all_trends.extend(ig_trends)

        # Score and filter trends
        scored_trends = self._score_and_filter_trends(all_trends)

        # Save to database
        for trend in scored_trends:
            self.db.save_trend(trend)

        logger.info(f"Detected {len(scored_trends)} relevant trends")
        return scored_trends

    def _get_twitter_trends(self) -> List[Dict]:
        """
        Get trending topics from Twitter.
        Note: Requires Twitter API credentials.
        """
        trends = []

        try:
            # This is a placeholder - actual implementation would use Twitter API v2
            # For demonstration, showing the structure
            logger.info("Fetching Twitter trends...")

            # In real implementation:
            # headers = {"Authorization": f"Bearer {os.getenv('TWITTER_BEARER_TOKEN')}"}
            # response = requests.get(
            #     "https://api.twitter.com/2/trends/available",
            #     headers=headers
            # )

            # Mock data for demonstration
            mock_trends = [
                {"topic": "morning workout routines", "volume": 15000},
                {"topic": "healthy meal prep", "volume": 8000},
                {"topic": "fitness motivation", "volume": 25000},
                {"topic": "celebrity gossip", "volume": 50000},  # Not relevant
            ]

            for trend in mock_trends:
                trends.append({
                    'topic': trend['topic'],
                    'source': 'twitter',
                    'volume': trend['volume'],
                    'detected_at': datetime.now()
                })

        except Exception as e:
            logger.error(f"Error fetching Twitter trends: {e}")

        return trends

    def _get_instagram_trends(self) -> List[Dict]:
        """
        Detect trends from Instagram hashtags and explore page.
        Note: This is more challenging due to Instagram's API limitations.
        """
        trends = []

        try:
            logger.info("Analyzing Instagram trends...")

            # In a real implementation, you might:
            # 1. Use Instagram Graph API to get hashtag search results
            # 2. Scrape explore page (against ToS, not recommended)
            # 3. Use third-party trend analysis services

            # Mock data for demonstration
            mock_ig_trends = [
                {"topic": "homeworkout", "volume": 12000},
                {"topic": "fitnessmotivation", "volume": 45000},
                {"topic": "healthylifestyle", "volume": 30000},
            ]

            for trend in mock_ig_trends:
                trends.append({
                    'topic': trend['topic'],
                    'source': 'instagram_explore',
                    'volume': trend['volume'],
                    'detected_at': datetime.now()
                })

        except Exception as e:
            logger.error(f"Error fetching Instagram trends: {e}")

        return trends

    def _score_and_filter_trends(self, trends: List[Dict]) -> List[Dict]:
        """
        Score trends based on relevance to niche and filter by threshold.
        Relevance scoring uses keyword matching and semantic similarity.
        """
        scored_trends = []

        for trend in trends:
            # Calculate relevance score
            relevance_score = self._calculate_relevance(trend['topic'])

            # Check volume threshold
            if trend['volume'] < self.min_volume:
                continue

            # Check relevance threshold
            if relevance_score < self.relevance_threshold:
                logger.debug(
                    f"Trend '{trend['topic']}' filtered out "
                    f"(relevance: {relevance_score:.2f})"
                )
                continue

            trend['relevance_score'] = relevance_score
            scored_trends.append(trend)

        # Sort by relevance score descending
        scored_trends.sort(key=lambda x: x['relevance_score'], reverse=True)

        return scored_trends

    def _calculate_relevance(self, topic: str) -> float:
        """
        Calculate how relevant a trend is to the configured niche.
        Uses simple keyword matching - could be enhanced with embeddings/ML.
        """
        topic_lower = topic.lower()
        niche_keywords_lower = [kw.lower() for kw in self.niche_keywords]

        # Exact match
        if any(keyword in topic_lower for keyword in niche_keywords_lower):
            return 1.0

        # Partial match - count overlapping words
        topic_words = set(re.findall(r'\w+', topic_lower))
        niche_words = set()
        for keyword in niche_keywords_lower:
            niche_words.update(re.findall(r'\w+', keyword))

        if not niche_words:
            return 0.0

        overlap = len(topic_words.intersection(niche_words))
        max_possible = len(niche_words)

        partial_score = overlap / max_possible if max_possible > 0 else 0.0

        # Boost score for multi-word matches
        if overlap > 1:
            partial_score = min(1.0, partial_score * 1.5)

        return partial_score

    def get_trending_hashtags(self, topic: str, count: int = 10) -> List[str]:
        """
        Generate relevant hashtags for a topic.
        Combines trend-specific and niche-general hashtags.
        """
        hashtags = []

        # Topic-specific hashtags
        topic_words = re.findall(r'\w+', topic)
        for word in topic_words:
            if len(word) > 3:  # Skip very short words
                hashtags.append(f"#{word.lower()}")

        # Add niche hashtags
        for keyword in self.niche_keywords:
            keyword_tag = keyword.replace(' ', '').lower()
            hashtags.append(f"#{keyword_tag}")

        # Add general engagement hashtags for the niche
        general_tags = [
            "#motivation",
            "#inspiration",
            "#lifestyle",
            "#goals",
            "#dailyinspiration"
        ]
        hashtags.extend(general_tags)

        # Remove duplicates and limit
        unique_hashtags = list(dict.fromkeys(hashtags))
        return unique_hashtags[:count]

    def is_trend_overused(self, topic: str, days: int = 7) -> bool:
        """
        Check if we've already posted about this trend recently.
        Prevents content repetition.
        """
        recent_posts = self.db.get_recent_posts(days=days)

        for post in recent_posts:
            if post['trend_topic'] and topic.lower() in post['trend_topic'].lower():
                logger.info(f"Trend '{topic}' was used recently")
                return True

        return False
