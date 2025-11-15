"""
Instagram posting module with rate limiting and error handling.
Handles authentication and posting to Instagram via instagrapi.
"""

import os
import logging
import time
from typing import Dict, Optional
from datetime import datetime
from pathlib import Path
from instagrapi import Client
from instagrapi.exceptions import (
    LoginRequired,
    PleaseWaitFewMinutes,
    ChallengeRequired,
    TwoFactorRequired
)

logger = logging.getLogger(__name__)


class InstagramPoster:
    """
    Manages Instagram authentication and posting.
    Includes rate limiting and robust error handling.
    """

    def __init__(self, config: Dict, database):
        self.config = config
        self.db = database
        self.client = None
        self.username = os.getenv('INSTAGRAM_USERNAME')
        self.password = os.getenv('INSTAGRAM_PASSWORD')
        self.max_retries = 3
        self.retry_delay = 60  # seconds

        # Rate limiting settings
        self.max_posts_per_day = config['safety']['max_posts_per_day']
        self.max_api_calls_per_hour = config['safety']['max_api_calls_per_hour']

    def login(self) -> bool:
        """
        Authenticate with Instagram.
        Returns True if successful, False otherwise.
        """
        if not self.username or not self.password:
            logger.error("Instagram credentials not configured")
            return False

        try:
            self.client = Client()

            # Try to load session if exists
            session_file = Path("instagram_session.json")
            if session_file.exists():
                logger.info("Loading existing Instagram session...")
                try:
                    self.client.load_settings(session_file)
                    self.client.login(self.username, self.password)
                    logger.info("Logged in using saved session")
                    return True
                except Exception as e:
                    logger.warning(f"Saved session invalid: {e}")

            # Fresh login
            logger.info("Performing fresh Instagram login...")
            self.client.login(self.username, self.password)

            # Save session for future use
            self.client.dump_settings(session_file)
            logger.info("Login successful, session saved")

            return True

        except TwoFactorRequired:
            logger.error("Two-factor authentication required - please handle manually")
            return False

        except ChallengeRequired as e:
            logger.error(f"Instagram challenge required: {e}")
            return False

        except Exception as e:
            logger.error(f"Login failed: {e}")
            return False

    def post(self, content: Dict) -> Optional[str]:
        """
        Post content to Instagram.
        Returns post ID if successful, None otherwise.
        """
        if not self.client:
            logger.error("Not logged in to Instagram")
            return None

        # Check rate limits
        if not self._check_rate_limits():
            logger.warning("Rate limit exceeded, cannot post")
            return None

        # Validate content
        if not self._validate_post_content(content):
            logger.error("Invalid post content")
            return None

        # Attempt posting with retries
        for attempt in range(self.max_retries):
            try:
                logger.info(f"Posting to Instagram (attempt {attempt + 1}/{self.max_retries})...")

                # Upload photo with caption
                media = self.client.photo_upload(
                    path=content['image_path'],
                    caption=content['caption']
                )

                # Record action for rate limiting
                self.db.record_rate_limit_action('post')

                post_id = media.pk
                logger.info(f"Successfully posted! Post ID: {post_id}")

                return str(post_id)

            except PleaseWaitFewMinutes as e:
                logger.warning(f"Instagram rate limit hit: {e}")
                if attempt < self.max_retries - 1:
                    wait_time = self.retry_delay * (attempt + 1)
                    logger.info(f"Waiting {wait_time} seconds before retry...")
                    time.sleep(wait_time)
                else:
                    logger.error("Max retries reached")
                    return None

            except LoginRequired:
                logger.warning("Login session expired, re-authenticating...")
                if self.login():
                    continue
                else:
                    logger.error("Re-authentication failed")
                    return None

            except Exception as e:
                logger.error(f"Error posting to Instagram: {e}")
                if attempt < self.max_retries - 1:
                    time.sleep(self.retry_delay)
                else:
                    return None

        return None

    def get_post_metrics(self, post_id: str) -> Optional[Dict[str, int]]:
        """
        Fetch engagement metrics for a post.
        Returns dict with likes, comments, reach, etc.
        """
        if not self.client:
            logger.error("Not logged in to Instagram")
            return None

        try:
            # Record API call for rate limiting
            self.db.record_rate_limit_action('api_call')

            media_info = self.client.media_info(post_id)

            metrics = {
                'likes': media_info.like_count,
                'comments': media_info.comment_count,
                'reach': getattr(media_info, 'reach_count', 0),
                'saves': getattr(media_info, 'save_count', 0)
            }

            logger.debug(f"Fetched metrics for post {post_id}: {metrics}")
            return metrics

        except Exception as e:
            logger.error(f"Error fetching post metrics: {e}")
            return None

    def _check_rate_limits(self) -> bool:
        """
        Check if we're within rate limits.
        Returns True if safe to post, False if limit exceeded.
        """
        # Check daily post limit
        posts_today = self.db.get_action_count('post', hours=24)
        if posts_today >= self.max_posts_per_day:
            logger.warning(
                f"Daily post limit reached: {posts_today}/{self.max_posts_per_day}"
            )
            return False

        # Check hourly API call limit
        api_calls_hour = self.db.get_action_count('api_call', hours=1)
        if api_calls_hour >= self.max_api_calls_per_hour:
            logger.warning(
                f"Hourly API limit reached: {api_calls_hour}/{self.max_api_calls_per_hour}"
            )
            return False

        return True

    def _validate_post_content(self, content: Dict) -> bool:
        """Validate post content before attempting to post."""
        required_fields = ['image_path', 'caption']

        for field in required_fields:
            if field not in content or not content[field]:
                logger.error(f"Missing required field: {field}")
                return False

        # Check image exists
        image_path = Path(content['image_path'])
        if not image_path.exists():
            logger.error(f"Image file not found: {image_path}")
            return False

        # Check caption length (Instagram limit is 2200 chars)
        if len(content['caption']) > 2200:
            logger.error(f"Caption too long: {len(content['caption'])} chars")
            return False

        return True

    def test_connection(self) -> bool:
        """
        Test Instagram connection by fetching account info.
        Returns True if connected and working.
        """
        if not self.client:
            return False

        try:
            user_info = self.client.account_info()
            logger.info(f"Connected as: {user_info.username}")
            return True
        except Exception as e:
            logger.error(f"Connection test failed: {e}")
            return False

    def logout(self):
        """Logout from Instagram."""
        if self.client:
            try:
                self.client.logout()
                logger.info("Logged out from Instagram")
            except Exception as e:
                logger.warning(f"Error during logout: {e}")
