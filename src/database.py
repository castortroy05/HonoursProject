"""
Database layer for managing posts, trends, and analytics.
Uses SQLite for simplicity and portability.
"""

import sqlite3
import json
from datetime import datetime
from typing import Dict, List, Optional, Any
from pathlib import Path
import logging

logger = logging.getLogger(__name__)


class Database:
    """Manages all database operations for the Instagram automation system."""

    def __init__(self, db_path: str = "instagram_automation.db"):
        self.db_path = db_path
        self.conn = None
        self._initialize_database()

    def _initialize_database(self):
        """Create database and tables if they don't exist."""
        self.conn = sqlite3.connect(self.db_path)
        self.conn.row_factory = sqlite3.Row  # Access columns by name

        cursor = self.conn.cursor()

        # Posts table - track all posted content
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                post_id TEXT UNIQUE,
                caption TEXT,
                image_path TEXT,
                hashtags TEXT,
                trend_topic TEXT,
                posted_at TIMESTAMP,
                likes INTEGER DEFAULT 0,
                comments INTEGER DEFAULT 0,
                reach INTEGER DEFAULT 0,
                saves INTEGER DEFAULT 0,
                engagement_rate REAL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Trends table - track detected trends
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS trends (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                topic TEXT,
                source TEXT,
                volume INTEGER,
                relevance_score REAL,
                detected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                used BOOLEAN DEFAULT 0,
                used_at TIMESTAMP
            )
        """)

        # Content history - prevent duplicates
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS content_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                content_hash TEXT UNIQUE,
                topic TEXT,
                caption_snippet TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Analytics snapshots - periodic performance tracking
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS analytics_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                total_posts INTEGER,
                total_likes INTEGER,
                total_comments INTEGER,
                avg_engagement_rate REAL,
                best_posting_time TEXT,
                top_performing_topics TEXT,
                snapshot_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Rate limiting tracker
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS rate_limits (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                action_type TEXT,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        self.conn.commit()
        logger.info(f"Database initialized at {self.db_path}")

    def save_post(self, post_data: Dict[str, Any]) -> int:
        """Save a new post to the database."""
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT INTO posts (
                post_id, caption, image_path, hashtags,
                trend_topic, posted_at
            ) VALUES (?, ?, ?, ?, ?, ?)
        """, (
            post_data.get('post_id'),
            post_data.get('caption'),
            post_data.get('image_path'),
            json.dumps(post_data.get('hashtags', [])),
            post_data.get('trend_topic'),
            post_data.get('posted_at', datetime.now())
        ))
        self.conn.commit()
        logger.info(f"Post saved: {post_data.get('post_id')}")
        return cursor.lastrowid

    def update_post_metrics(self, post_id: str, metrics: Dict[str, int]):
        """Update engagement metrics for a post."""
        engagement_rate = 0
        if 'reach' in metrics and metrics['reach'] > 0:
            engagement_rate = (
                (metrics.get('likes', 0) + metrics.get('comments', 0) * 2)
                / metrics['reach']
            )

        cursor = self.conn.cursor()
        cursor.execute("""
            UPDATE posts
            SET likes = ?, comments = ?, reach = ?, saves = ?, engagement_rate = ?
            WHERE post_id = ?
        """, (
            metrics.get('likes', 0),
            metrics.get('comments', 0),
            metrics.get('reach', 0),
            metrics.get('saves', 0),
            engagement_rate,
            post_id
        ))
        self.conn.commit()
        logger.debug(f"Metrics updated for post {post_id}")

    def save_trend(self, trend_data: Dict[str, Any]) -> int:
        """Save a detected trend."""
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT INTO trends (topic, source, volume, relevance_score)
            VALUES (?, ?, ?, ?)
        """, (
            trend_data['topic'],
            trend_data['source'],
            trend_data['volume'],
            trend_data['relevance_score']
        ))
        self.conn.commit()
        return cursor.lastrowid

    def mark_trend_used(self, trend_id: int):
        """Mark a trend as used for content."""
        cursor = self.conn.cursor()
        cursor.execute("""
            UPDATE trends SET used = 1, used_at = ? WHERE id = ?
        """, (datetime.now(), trend_id))
        self.conn.commit()

    def get_unused_trends(self, limit: int = 10) -> List[Dict]:
        """Get unused trends sorted by relevance and recency."""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT * FROM trends
            WHERE used = 0
            ORDER BY relevance_score DESC, detected_at DESC
            LIMIT ?
        """, (limit,))
        return [dict(row) for row in cursor.fetchall()]

    def is_content_duplicate(self, content_hash: str) -> bool:
        """Check if similar content has been posted before."""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT COUNT(*) as count FROM content_history
            WHERE content_hash = ?
        """, (content_hash,))
        return cursor.fetchone()['count'] > 0

    def save_content_hash(self, content_hash: str, topic: str, caption_snippet: str):
        """Save content hash to prevent duplicates."""
        cursor = self.conn.cursor()
        try:
            cursor.execute("""
                INSERT INTO content_history (content_hash, topic, caption_snippet)
                VALUES (?, ?, ?)
            """, (content_hash, topic, caption_snippet[:100]))
            self.conn.commit()
        except sqlite3.IntegrityError:
            logger.warning(f"Content hash already exists: {content_hash}")

    def get_recent_posts(self, days: int = 30) -> List[Dict]:
        """Get posts from the last N days."""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT * FROM posts
            WHERE posted_at >= datetime('now', '-' || ? || ' days')
            ORDER BY posted_at DESC
        """, (days,))
        return [dict(row) for row in cursor.fetchall()]

    def get_posting_stats(self, days: int = 30) -> Dict[str, Any]:
        """Get aggregated posting statistics."""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT
                COUNT(*) as total_posts,
                AVG(likes) as avg_likes,
                AVG(comments) as avg_comments,
                AVG(engagement_rate) as avg_engagement_rate,
                MAX(likes) as max_likes
            FROM posts
            WHERE posted_at >= datetime('now', '-' || ? || ' days')
        """, (days,))
        return dict(cursor.fetchone())

    def get_best_performing_posts(self, limit: int = 5) -> List[Dict]:
        """Get top performing posts by engagement rate."""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT * FROM posts
            WHERE engagement_rate > 0
            ORDER BY engagement_rate DESC
            LIMIT ?
        """, (limit,))
        return [dict(row) for row in cursor.fetchall()]

    def record_rate_limit_action(self, action_type: str):
        """Record an action for rate limiting."""
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT INTO rate_limits (action_type) VALUES (?)
        """, (action_type,))
        self.conn.commit()

    def get_action_count(self, action_type: str, hours: int = 1) -> int:
        """Get count of actions in the last N hours."""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT COUNT(*) as count FROM rate_limits
            WHERE action_type = ?
            AND timestamp >= datetime('now', '-' || ? || ' hours')
        """, (action_type, hours))
        return cursor.fetchone()['count']

    def cleanup_old_data(self, days: int = 90):
        """Clean up old data to keep database size manageable."""
        cursor = self.conn.cursor()

        # Clean old rate limit records
        cursor.execute("""
            DELETE FROM rate_limits
            WHERE timestamp < datetime('now', '-7 days')
        """)

        # Archive very old trends
        cursor.execute("""
            DELETE FROM trends
            WHERE detected_at < datetime('now', '-' || ? || ' days')
        """, (days,))

        self.conn.commit()
        logger.info(f"Cleaned up data older than {days} days")

    def close(self):
        """Close database connection."""
        if self.conn:
            self.conn.close()
            logger.info("Database connection closed")
