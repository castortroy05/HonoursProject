#!/usr/bin/env python3
"""
Main entry point for the Instagram Automation System.
Initializes all modules and starts the scheduler.
"""

import os
import sys
import logging
import argparse
from pathlib import Path
from dotenv import load_dotenv
import yaml

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / 'src'))

from database import Database
from trend_detector import TrendDetector
from content_generator import ContentGenerator
from content_strategy import ContentStrategy
from instagram_poster import InstagramPoster
from analytics import Analytics
from scheduler import PostingScheduler


def setup_logging(level: str = "INFO"):
    """Configure logging for the application."""
    log_level = getattr(logging, level.upper(), logging.INFO)

    # Create logs directory
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)

    # Configure logging
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(log_dir / "instagram_automation.log"),
            logging.StreamHandler(sys.stdout)
        ]
    )


def load_config() -> dict:
    """Load configuration from YAML file."""
    config_path = Path("config/config.yaml")

    if not config_path.exists():
        raise FileNotFoundError(f"Configuration file not found: {config_path}")

    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)

    return config


def validate_environment():
    """Validate required environment variables are set."""
    required_vars = ['INSTAGRAM_USERNAME', 'INSTAGRAM_PASSWORD', 'OPENAI_API_KEY']
    missing_vars = []

    for var in required_vars:
        if not os.getenv(var):
            missing_vars.append(var)

    if missing_vars:
        print("❌ Missing required environment variables:")
        for var in missing_vars:
            print(f"   - {var}")
        print("\nPlease copy .env.example to .env and configure your credentials.")
        return False

    return True


def main():
    """Main application entry point."""
    parser = argparse.ArgumentParser(
        description="Instagram Automation System - AI-powered content posting"
    )
    parser.add_argument(
        '--mode',
        choices=['run', 'once', 'analytics', 'test'],
        default='run',
        help='Operating mode: run (continuous), once (single post), analytics (report), test (connection test)'
    )
    parser.add_argument(
        '--log-level',
        choices=['DEBUG', 'INFO', 'WARNING', 'ERROR'],
        default='INFO',
        help='Logging level'
    )

    args = parser.parse_args()

    # Setup
    setup_logging(args.log_level)
    logger = logging.getLogger(__name__)

    print("\n" + "="*60)
    print("🤖 Instagram Automation System")
    print("="*60 + "\n")

    # Load environment variables
    load_dotenv()

    # Validate environment
    if not validate_environment():
        sys.exit(1)

    # Load configuration
    try:
        config = load_config()
        logger.info("Configuration loaded successfully")
    except Exception as e:
        logger.error(f"Failed to load configuration: {e}")
        sys.exit(1)

    # Initialize database
    db = Database()

    # Initialize modules
    logger.info("Initializing modules...")

    trend_detector = TrendDetector(config, db)
    content_generator = ContentGenerator(config, db)
    content_strategy = ContentStrategy(config, db)
    instagram_poster = InstagramPoster(config, db)
    analytics_module = Analytics(config, db)

    # Initialize scheduler
    scheduler = PostingScheduler(
        config=config,
        database=db,
        trend_detector=trend_detector,
        content_generator=content_generator,
        content_strategy=content_strategy,
        instagram_poster=instagram_poster,
        analytics=analytics_module
    )

    logger.info("All modules initialized")

    # Execute based on mode
    try:
        if args.mode == 'test':
            logger.info("Running connection test...")
            if instagram_poster.login():
                if instagram_poster.test_connection():
                    print("✅ Instagram connection successful!")
                else:
                    print("❌ Instagram connection test failed")
            else:
                print("❌ Instagram login failed")

        elif args.mode == 'analytics':
            logger.info("Generating analytics report...")
            if instagram_poster.login():
                analytics_module.update_post_metrics(instagram_poster)
            insights = analytics_module.generate_insights()
            analytics_module.print_report(insights)

        elif args.mode == 'once':
            logger.info("Running single posting workflow...")
            if instagram_poster.login():
                scheduler.run_once()
            else:
                logger.error("Failed to login to Instagram")

        elif args.mode == 'run':
            logger.info("Starting continuous scheduler...")
            if instagram_poster.login():
                scheduler.start()
            else:
                logger.error("Failed to login to Instagram")
                sys.exit(1)

    except KeyboardInterrupt:
        logger.info("\nShutdown requested by user")
    except Exception as e:
        logger.error(f"Unexpected error: {e}", exc_info=True)
    finally:
        # Cleanup
        instagram_poster.logout()
        db.close()
        logger.info("Application stopped")


if __name__ == "__main__":
    main()
