"""
Content strategy module - intelligent decision making about what to post.
Analyzes trends, past performance, and diversity to create optimal posting strategy.
"""

import logging
from typing import Dict, List, Optional
from datetime import datetime, timedelta
import random

logger = logging.getLogger(__name__)


class ContentStrategy:
    """
    Intelligent content strategy that decides what to post and when.
    Balances trend-chasing with content diversity and audience engagement.
    """

    def __init__(self, config: Dict, database):
        self.config = config
        self.db = database
        self.min_time_between_similar = config['content']['diversity']['min_time_between_similar_posts']
        self.topic_rotation = config['content']['diversity']['topic_rotation']

    def select_next_post_topic(self) -> Optional[Dict]:
        """
        Select the next topic to post about based on trends, diversity, and performance.
        Returns a dict with trend info or None if no suitable topic found.
        """
        # Get unused trends from database
        available_trends = self.db.get_unused_trends(limit=20)

        if not available_trends:
            logger.warning("No available trends found")
            return None

        # Filter out recently used similar topics
        diverse_trends = self._filter_for_diversity(available_trends)

        if not diverse_trends:
            logger.warning("All trends filtered out for diversity")
            # Fall back to least recent trend if all filtered
            return available_trends[0] if available_trends else None

        # Score trends based on multiple factors
        scored_trends = self._score_trends(diverse_trends)

        # Select best trend
        best_trend = scored_trends[0]

        logger.info(
            f"Selected topic: '{best_trend['topic']}' "
            f"(score: {best_trend.get('final_score', 0):.2f})"
        )

        return best_trend

    def _filter_for_diversity(self, trends: List[Dict]) -> List[Dict]:
        """
        Filter trends to ensure content diversity.
        Removes trends too similar to recent posts.
        """
        recent_posts = self.db.get_recent_posts(
            days=self.min_time_between_similar // 24  # Convert hours to days
        )

        recent_topics = [post['trend_topic'] for post in recent_posts if post['trend_topic']]

        diverse_trends = []

        for trend in trends:
            # Check if this trend is too similar to recent posts
            is_similar = False

            for recent_topic in recent_topics:
                if self._calculate_topic_similarity(trend['topic'], recent_topic) > 0.7:
                    is_similar = True
                    logger.debug(
                        f"Filtered '{trend['topic']}' - too similar to recent '{recent_topic}'"
                    )
                    break

            if not is_similar:
                diverse_trends.append(trend)

        return diverse_trends

    def _calculate_topic_similarity(self, topic1: str, topic2: str) -> float:
        """
        Calculate similarity between two topics (0-1).
        Simple word overlap method - could be enhanced with embeddings.
        """
        words1 = set(topic1.lower().split())
        words2 = set(topic2.lower().split())

        if not words1 or not words2:
            return 0.0

        intersection = words1.intersection(words2)
        union = words1.union(words2)

        return len(intersection) / len(union) if union else 0.0

    def _score_trends(self, trends: List[Dict]) -> List[Dict]:
        """
        Score trends based on multiple factors:
        - Relevance to niche
        - Trend volume/popularity
        - Recency
        - Historical performance of similar topics
        """
        scored_trends = []
        past_performance = self._get_topic_performance_history()

        for trend in trends:
            score = 0.0

            # Factor 1: Relevance score (0-1) - weight 40%
            relevance = trend.get('relevance_score', 0.5)
            score += relevance * 0.4

            # Factor 2: Trend volume (normalized) - weight 30%
            volume_score = self._normalize_volume(trend['volume'])
            score += volume_score * 0.3

            # Factor 3: Recency (newer = better) - weight 15%
            recency_score = self._calculate_recency_score(trend['detected_at'])
            score += recency_score * 0.15

            # Factor 4: Historical performance of similar topics - weight 15%
            performance_score = self._get_similar_topic_performance(
                trend['topic'],
                past_performance
            )
            score += performance_score * 0.15

            trend['final_score'] = score
            scored_trends.append(trend)

        # Sort by final score descending
        scored_trends.sort(key=lambda x: x['final_score'], reverse=True)

        return scored_trends

    def _normalize_volume(self, volume: int) -> float:
        """
        Normalize trend volume to 0-1 scale.
        Uses logarithmic scale to handle wide range of volumes.
        """
        import math

        if volume <= 0:
            return 0.0

        # Log scale with base threshold
        base_threshold = 1000
        max_threshold = 100000

        if volume < base_threshold:
            return volume / base_threshold

        log_volume = math.log10(volume)
        log_max = math.log10(max_threshold)
        log_base = math.log10(base_threshold)

        normalized = (log_volume - log_base) / (log_max - log_base)
        return min(1.0, normalized)

    def _calculate_recency_score(self, detected_at) -> float:
        """
        Calculate recency score (1.0 = just detected, decreases over time).
        """
        if isinstance(detected_at, str):
            detected_at = datetime.fromisoformat(detected_at)

        hours_old = (datetime.now() - detected_at).total_seconds() / 3600

        # Newer trends score higher (exponential decay)
        max_hours = self.config['trends']['recency_hours']
        if hours_old >= max_hours:
            return 0.1  # Minimum score for very old trends

        score = 1.0 - (hours_old / max_hours)
        return max(0.1, score)

    def _get_topic_performance_history(self) -> Dict[str, float]:
        """
        Get average engagement rate for different topic keywords.
        Used to prefer topics that have historically performed well.
        """
        best_posts = self.db.get_best_performing_posts(limit=20)

        topic_performance = {}

        for post in best_posts:
            if not post['trend_topic']:
                continue

            # Extract keywords from topic
            words = post['trend_topic'].lower().split()
            engagement = post.get('engagement_rate', 0)

            for word in words:
                if len(word) > 3:  # Skip short words
                    if word not in topic_performance:
                        topic_performance[word] = []
                    topic_performance[word].append(engagement)

        # Average the engagement rates
        avg_performance = {}
        for word, rates in topic_performance.items():
            avg_performance[word] = sum(rates) / len(rates) if rates else 0

        return avg_performance

    def _get_similar_topic_performance(
        self,
        topic: str,
        performance_history: Dict[str, float]
    ) -> float:
        """
        Get performance score for a topic based on historical data.
        Returns 0-1 score.
        """
        if not performance_history:
            return 0.5  # Neutral score if no history

        topic_words = topic.lower().split()
        matching_scores = []

        for word in topic_words:
            if word in performance_history:
                matching_scores.append(performance_history[word])

        if not matching_scores:
            return 0.5  # Neutral score if no matching history

        # Average of matching word performances
        avg_score = sum(matching_scores) / len(matching_scores)

        # Normalize to 0-1 (assuming engagement rate is typically 0-0.1)
        normalized = min(1.0, avg_score * 10)
        return normalized

    def should_post_now(self) -> bool:
        """
        Decide if we should post right now based on:
        - Daily post limit
        - Time of day (optimal posting times)
        - Last post timing
        """
        # Check daily limit
        today_posts = self._get_posts_today()
        max_posts = self.config['posting']['frequency_per_day']

        if len(today_posts) >= max_posts:
            logger.info(f"Daily post limit reached ({max_posts})")
            return False

        # Check if it's an optimal posting time
        current_hour = datetime.now().hour
        optimal_times = self.config['posting']['optimal_times']

        optimal_hours = [int(time.split(':')[0]) for time in optimal_times]

        # Allow ±1 hour window for optimal times
        is_optimal_time = any(
            abs(current_hour - optimal_hour) <= 1
            for optimal_hour in optimal_hours
        )

        if not is_optimal_time:
            logger.info(f"Not an optimal posting time (current: {current_hour}:00)")
            return False

        # Check minimum gap since last post (at least 3 hours)
        if today_posts:
            last_post = today_posts[0]  # Most recent
            last_post_time = datetime.fromisoformat(last_post['posted_at'])
            hours_since_last = (datetime.now() - last_post_time).total_seconds() / 3600

            if hours_since_last < 3:
                logger.info(f"Too soon since last post ({hours_since_last:.1f} hours)")
                return False

        logger.info("Optimal time to post!")
        return True

    def _get_posts_today(self) -> List[Dict]:
        """Get all posts made today."""
        all_posts = self.db.get_recent_posts(days=1)

        today_posts = []
        today = datetime.now().date()

        for post in all_posts:
            post_date = datetime.fromisoformat(post['posted_at']).date()
            if post_date == today:
                today_posts.append(post)

        return today_posts
