# Automated Instagram Content Poster

An intelligent, AI-powered Instagram automation system that creates and posts trend-based content to grow your following.

## Features

- **Trend Detection**: Analyzes trending topics and hashtags relevant to your niche
- **AI Content Generation**: Creates images and captions using AI models
- **Smart Scheduling**: Posts at optimal times based on engagement analytics
- **Content Strategy**: Intelligent decision-making about what to post
- **Rate Limiting**: Respects Instagram's API limits and best practices
- **Analytics Tracking**: Learns from post performance over time
- **Duplicate Prevention**: Ensures content diversity

## Architecture

```
├── src/
│   ├── trend_detector.py      # Trend analysis and scoring
│   ├── content_generator.py   # AI-powered content creation
│   ├── instagram_poster.py    # Instagram API integration
│   ├── scheduler.py            # Smart post scheduling
│   ├── content_strategy.py    # Decision logic for what to post
│   ├── analytics.py            # Performance tracking
│   └── database.py             # Data persistence
├── config/
│   └── config.yaml             # Configuration settings
├── .env.example                # Environment variables template
├── requirements.txt            # Python dependencies
└── main.py                     # Application entry point
```

## Setup

1. Clone the repository
2. Install dependencies: `pip install -r requirements.txt`
3. Copy `.env.example` to `.env` and configure your API keys
4. Configure `config/config.yaml` for your niche and preferences
5. Run: `python main.py`

## Configuration

See `config/config.yaml` for:
- Niche keywords and topics
- Posting frequency and optimal times
- Content preferences (image style, caption tone)
- AI model settings

## API Keys Required

- Instagram Graph API credentials
- OpenAI API key (for content generation)
- Optional: Twitter API (for trend detection)

## Safety Features

- Rate limiting to avoid Instagram bans
- Duplicate content detection
- Manual approval mode for testing
- Comprehensive error handling and logging

## License

MIT
