"""
Analytics module for tracking and analyzing post performance.
Learns from engagement data to optimize future content strategy.
"""

import logging
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from collections import defaultdict

logger = logging.getLogger(__name__)


class Analytics:
    """
    Tracks post performance and generates insights.
    Helps optimize posting times, topics, and content style.
    """

    def __init__(self, config: Dict, database):
        self.config = config
        self.db = database
        self.track_metrics = config['analytics']['track_metrics']
        self.learning_window = config['analytics']['learning_window_days']
        self.min_posts_for_insights = config['analytics']['min_posts_for_insights']

    def update_post_metrics(self, instagram_poster) -> int:
        """
        Fetch and update metrics for all recent posts.
        Returns number of posts updated.
        """
        recent_posts = self.db.get_recent_posts(days=7)  # Check last week

        updated_count = 0

        for post in recent_posts:
            if not post['post_id']:
                continue

            try:
                metrics = instagram_poster.get_post_metrics(post['post_id'])

                if metrics:
                    self.db.update_post_metrics(post['post_id'], metrics)
                    updated_count += 1
                    logger.debug(f"Updated metrics for post {post['post_id']}")

            except Exception as e:
                logger.warning(f"Failed to update metrics for post {post['post_id']}: {e}")

        logger.info(f"Updated metrics for {updated_count} posts")
        return updated_count

    def generate_insights(self) -> Dict:
        """
        Generate insights from historical post performance.
        Returns dict with actionable insights.
        """
        posts = self.db.get_recent_posts(days=self.learning_window)

        if len(posts) < self.min_posts_for_insights:
            logger.info(
                f"Not enough posts for insights "
                f"({len(posts)}/{self.min_posts_for_insights})"
            )
            return {
                'status': 'insufficient_data',
                'posts_analyzed': len(posts),
                'posts_needed': self.min_posts_for_insights
            }

        insights = {
            'status': 'success',
            'posts_analyzed': len(posts),
            'period_days': self.learning_window,
            'overall_performance': self._analyze_overall_performance(posts),
            'best_posting_times': self._find_best_posting_times(posts),
            'top_topics': self._analyze_top_topics(posts),
            'engagement_trends': self._analyze_engagement_trends(posts),
            'recommendations': []
        }

        # Generate recommendations
        insights['recommendations'] = self._generate_recommendations(insights)

        logger.info(f"Generated insights from {len(posts)} posts")
        return insights

    def _analyze_overall_performance(self, posts: List[Dict]) -> Dict:
        """Calculate overall performance metrics."""
        total_likes = sum(p.get('likes', 0) for p in posts)
        total_comments = sum(p.get('comments', 0) for p in posts)
        total_reach = sum(p.get('reach', 0) for p in posts)

        avg_engagement_rate = sum(
            p.get('engagement_rate', 0) for p in posts
        ) / len(posts) if posts else 0

        return {
            'total_posts': len(posts),
            'total_likes': total_likes,
            'total_comments': total_comments,
            'total_reach': total_reach,
            'avg_likes_per_post': total_likes / len(posts) if posts else 0,
            'avg_comments_per_post': total_comments / len(posts) if posts else 0,
            'avg_engagement_rate': avg_engagement_rate
        }

    def _find_best_posting_times(self, posts: List[Dict]) -> List[Dict]:
        """
        Analyze which posting times get best engagement.
        Returns list of hour slots sorted by performance.
        """
        hourly_performance = defaultdict(lambda: {'total_engagement': 0, 'count': 0})

        for post in posts:
            if not post.get('posted_at'):
                continue

            post_time = datetime.fromisoformat(post['posted_at'])
            hour = post_time.hour
            engagement = post.get('engagement_rate', 0)

            hourly_performance[hour]['total_engagement'] += engagement
            hourly_performance[hour]['count'] += 1

        # Calculate average engagement per hour
        results = []
        for hour, data in hourly_performance.items():
            if data['count'] > 0:
                avg_engagement = data['total_engagement'] / data['count']
                results.append({
                    'hour': hour,
                    'avg_engagement_rate': avg_engagement,
                    'posts_count': data['count']
                })

        # Sort by engagement rate
        results.sort(key=lambda x: x['avg_engagement_rate'], reverse=True)

        return results[:5]  # Top 5 hours

    def _analyze_top_topics(self, posts: List[Dict]) -> List[Dict]:
        """
        Find which topics/trends performed best.
        """
        topic_performance = defaultdict(lambda: {
            'total_engagement': 0,
            'count': 0,
            'total_likes': 0,
            'total_comments': 0
        })

        for post in posts:
            topic = post.get('trend_topic')
            if not topic:
                continue

            engagement = post.get('engagement_rate', 0)
            likes = post.get('likes', 0)
            comments = post.get('comments', 0)

            topic_performance[topic]['total_engagement'] += engagement
            topic_performance[topic]['count'] += 1
            topic_performance[topic]['total_likes'] += likes
            topic_performance[topic]['total_comments'] += comments

        # Calculate averages
        results = []
        for topic, data in topic_performance.items():
            if data['count'] > 0:
                results.append({
                    'topic': topic,
                    'avg_engagement_rate': data['total_engagement'] / data['count'],
                    'posts_count': data['count'],
                    'total_likes': data['total_likes'],
                    'total_comments': data['total_comments']
                })

        # Sort by engagement rate
        results.sort(key=lambda x: x['avg_engagement_rate'], reverse=True)

        return results[:10]  # Top 10 topics

    def _analyze_engagement_trends(self, posts: List[Dict]) -> Dict:
        """
        Analyze if engagement is trending up or down over time.
        """
        # Sort posts by date
        sorted_posts = sorted(
            posts,
            key=lambda x: x.get('posted_at', ''),
            reverse=False  # Oldest first
        )

        if len(sorted_posts) < 2:
            return {'trend': 'unknown', 'reason': 'insufficient_data'}

        # Split into first half and second half
        mid_point = len(sorted_posts) // 2
        first_half = sorted_posts[:mid_point]
        second_half = sorted_posts[mid_point:]

        avg_engagement_first = sum(
            p.get('engagement_rate', 0) for p in first_half
        ) / len(first_half) if first_half else 0

        avg_engagement_second = sum(
            p.get('engagement_rate', 0) for p in second_half
        ) / len(second_half) if second_half else 0

        # Calculate trend
        if avg_engagement_second > avg_engagement_first * 1.1:
            trend = 'improving'
        elif avg_engagement_second < avg_engagement_first * 0.9:
            trend = 'declining'
        else:
            trend = 'stable'

        change_percent = (
            ((avg_engagement_second - avg_engagement_first) / avg_engagement_first * 100)
            if avg_engagement_first > 0 else 0
        )

        return {
            'trend': trend,
            'change_percent': round(change_percent, 2),
            'earlier_period_avg': avg_engagement_first,
            'recent_period_avg': avg_engagement_second
        }

    def _generate_recommendations(self, insights: Dict) -> List[str]:
        """
        Generate actionable recommendations based on insights.
        """
        recommendations = []

        # Posting time recommendations
        best_times = insights.get('best_posting_times', [])
        if best_times:
            top_hour = best_times[0]['hour']
            recommendations.append(
                f"Post around {top_hour}:00 for best engagement "
                f"(avg rate: {best_times[0]['avg_engagement_rate']:.3f})"
            )

        # Topic recommendations
        top_topics = insights.get('top_topics', [])
        if top_topics:
            best_topic = top_topics[0]
            recommendations.append(
                f"Topics like '{best_topic['topic']}' perform well "
                f"(engagement: {best_topic['avg_engagement_rate']:.3f})"
            )

        # Engagement trend recommendations
        engagement_trend = insights.get('engagement_trends', {})
        if engagement_trend.get('trend') == 'declining':
            recommendations.append(
                f"Engagement is declining ({engagement_trend.get('change_percent', 0):.1f}%). "
                "Consider varying content style or posting times."
            )
        elif engagement_trend.get('trend') == 'improving':
            recommendations.append(
                f"Engagement is improving ({engagement_trend.get('change_percent', 0):.1f}%)! "
                "Keep up the current strategy."
            )

        # Overall performance recommendations
        overall = insights.get('overall_performance', {})
        avg_engagement = overall.get('avg_engagement_rate', 0)

        if avg_engagement < 0.01:
            recommendations.append(
                "Low engagement rate. Try more engaging captions with clear CTAs."
            )
        elif avg_engagement > 0.05:
            recommendations.append(
                "Excellent engagement rate! Your content resonates well with your audience."
            )

        return recommendations

    def print_report(self, insights: Dict):
        """Print a formatted analytics report."""
        print("\n" + "="*60)
        print("📊 INSTAGRAM ANALYTICS REPORT")
        print("="*60)

        if insights['status'] != 'success':
            print(f"\n⚠️  {insights.get('status', 'unknown')}")
            print(f"Posts analyzed: {insights.get('posts_analyzed', 0)}")
            print(f"Minimum posts needed: {insights.get('posts_needed', 0)}")
            return

        overall = insights['overall_performance']
        print(f"\n📈 Overall Performance ({insights['period_days']} days)")
        print(f"   Total Posts: {overall['total_posts']}")
        print(f"   Total Likes: {overall['total_likes']}")
        print(f"   Total Comments: {overall['total_comments']}")
        print(f"   Avg Engagement Rate: {overall['avg_engagement_rate']:.3f}")

        print(f"\n⏰ Best Posting Times")
        for time_slot in insights['best_posting_times'][:3]:
            print(
                f"   {time_slot['hour']:02d}:00 - "
                f"Engagement: {time_slot['avg_engagement_rate']:.3f} "
                f"({time_slot['posts_count']} posts)"
            )

        print(f"\n🔥 Top Performing Topics")
        for topic in insights['top_topics'][:5]:
            print(
                f"   {topic['topic']} - "
                f"Engagement: {topic['avg_engagement_rate']:.3f}"
            )

        trend = insights['engagement_trends']
        print(f"\n📉 Engagement Trend: {trend['trend'].upper()}")
        print(f"   Change: {trend['change_percent']:+.1f}%")

        print(f"\n💡 Recommendations")
        for rec in insights['recommendations']:
            print(f"   • {rec}")

        print("\n" + "="*60 + "\n")
