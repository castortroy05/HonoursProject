"""
Scheduler module for orchestrating automated posting.
Coordinates trend detection, content generation, and posting.
"""

import logging
import schedule
import time
from datetime import datetime
from typing import Dict

logger = logging.getLogger(__name__)


class PostingScheduler:
    """
    Orchestrates the entire posting workflow on a schedule.
    Coordinates all modules to automate the posting process.
    """

    def __init__(
        self,
        config: Dict,
        database,
        trend_detector,
        content_generator,
        content_strategy,
        instagram_poster,
        analytics
    ):
        self.config = config
        self.db = database
        self.trend_detector = trend_detector
        self.content_generator = content_generator
        self.strategy = content_strategy
        self.poster = instagram_poster
        self.analytics = analytics

        self.manual_approval = config.get('safety', {}).get('manual_approval', False)

    def start(self):
        """
        Start the scheduler with configured posting times.
        """
        logger.info("Starting posting scheduler...")

        # Schedule trend detection (every 6 hours)
        schedule.every(6).hours.do(self._detect_trends_job)

        # Schedule posting attempts at optimal times
        optimal_times = self.config['posting']['optimal_times']
        for time_str in optimal_times:
            schedule.every().day.at(time_str).do(self._posting_job)
            logger.info(f"Scheduled posting check for {time_str}")

        # Schedule analytics updates (daily)
        schedule.every().day.at("00:00").do(self._analytics_job)

        # Schedule database cleanup (weekly)
        schedule.every().monday.at("02:00").do(self._cleanup_job)

        # Run initial trend detection
        logger.info("Running initial trend detection...")
        self._detect_trends_job()

        # Main loop
        logger.info("Scheduler running. Press Ctrl+C to stop.")
        try:
            while True:
                schedule.run_pending()
                time.sleep(60)  # Check every minute
        except KeyboardInterrupt:
            logger.info("Scheduler stopped by user")
            self._shutdown()

    def run_once(self):
        """
        Run the posting workflow once (for testing).
        Useful for manual testing without waiting for schedule.
        """
        logger.info("Running posting workflow once...")

        # Detect trends
        self._detect_trends_job()

        # Attempt to create and post
        self._posting_job()

        logger.info("Single run completed")

    def _detect_trends_job(self):
        """Scheduled job to detect trends."""
        try:
            logger.info("🔍 Detecting trends...")
            trends = self.trend_detector.detect_trends()
            logger.info(f"Detected {len(trends)} relevant trends")
        except Exception as e:
            logger.error(f"Error in trend detection job: {e}")

    def _posting_job(self):
        """
        Scheduled job to attempt posting.
        Full workflow: check if should post -> select topic -> generate content -> post.
        """
        try:
            logger.info("📝 Checking if it's time to post...")

            # Check if we should post now
            if not self.strategy.should_post_now():
                logger.info("Not an optimal time to post, skipping")
                return

            # Select next topic
            logger.info("Selecting topic...")
            trend = self.strategy.select_next_post_topic()

            if not trend:
                logger.warning("No suitable trend found for posting")
                return

            logger.info(f"Selected trend: {trend['topic']}")

            # Generate hashtags
            hashtags = self.trend_detector.get_trending_hashtags(
                trend['topic'],
                count=self.config['content']['caption']['max_hashtags']
            )

            # Generate content
            logger.info("Generating content...")
            content = self.content_generator.generate_content(
                trend['topic'],
                hashtags
            )

            if not content:
                logger.error("Content generation failed")
                return

            # Validate content
            is_valid, reason = self.content_generator.validate_content(content)
            if not is_valid:
                logger.error(f"Content validation failed: {reason}")
                return

            logger.info("Content generated successfully!")

            # Manual approval if enabled
            if self.manual_approval:
                if not self._request_manual_approval(content):
                    logger.info("Post not approved, skipping")
                    return

            # Post to Instagram
            logger.info("Posting to Instagram...")
            post_id = self.poster.post(content)

            if not post_id:
                logger.error("Failed to post to Instagram")
                return

            # Save to database
            post_data = {
                'post_id': post_id,
                'caption': content['caption'],
                'image_path': content['image_path'],
                'hashtags': content.get('hashtags', []),
                'trend_topic': trend['topic'],
                'posted_at': datetime.now()
            }

            self.db.save_post(post_data)

            # Mark trend as used
            if 'id' in trend:
                self.db.mark_trend_used(trend['id'])

            logger.info(f"✅ Successfully posted! Post ID: {post_id}")

        except Exception as e:
            logger.error(f"Error in posting job: {e}", exc_info=True)

    def _analytics_job(self):
        """Scheduled job to update analytics."""
        try:
            logger.info("📊 Updating analytics...")

            # Update post metrics
            self.analytics.update_post_metrics(self.poster)

            # Generate and print insights
            insights = self.analytics.generate_insights()

            if insights['status'] == 'success':
                self.analytics.print_report(insights)

        except Exception as e:
            logger.error(f"Error in analytics job: {e}")

    def _cleanup_job(self):
        """Scheduled job to clean up old data."""
        try:
            logger.info("🧹 Running database cleanup...")
            self.db.cleanup_old_data(days=90)
        except Exception as e:
            logger.error(f"Error in cleanup job: {e}")

    def _request_manual_approval(self, content: Dict) -> bool:
        """
        Request manual approval for a post (if manual_approval enabled).
        Returns True if approved, False otherwise.
        """
        print("\n" + "="*60)
        print("📋 POST PREVIEW - MANUAL APPROVAL REQUIRED")
        print("="*60)
        print(f"\nTopic: {content.get('trend_topic', 'N/A')}")
        print(f"Image: {content.get('image_path', 'N/A')}")
        print(f"\nCaption:\n{content.get('caption', 'N/A')}")
        print("\n" + "="*60)

        response = input("\nApprove this post? (yes/no): ").strip().lower()
        return response in ['yes', 'y']

    def _shutdown(self):
        """Clean shutdown of the scheduler."""
        logger.info("Shutting down scheduler...")

        # Logout from Instagram
        if self.poster:
            self.poster.logout()

        # Close database
        if self.db:
            self.db.close()

        logger.info("Shutdown complete")
