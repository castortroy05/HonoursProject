# Architecture Overview

## System Design Philosophy

This Instagram automation system is built with several key principles:

1. **Separation of Concerns**: Each module has a single, well-defined responsibility
2. **Data-Driven Decisions**: Uses analytics to optimize posting strategy over time
3. **Safety First**: Rate limiting and duplicate prevention built-in
4. **Maintainability**: Clean, documented code with logging throughout
5. **Extensibility**: Easy to add new trend sources or content generators

## Module Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                         main.py                             │
│                  (Application Coordinator)                   │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                      scheduler.py                           │
│               (Orchestration & Scheduling)                   │
└─────────────────────────────────────────────────────────────┘
         │              │              │              │
         ▼              ▼              ▼              ▼
┌──────────────┐ ┌──────────────┐ ┌──────────────┐ ┌──────────────┐
│trend_detector│ │content_gen   │ │content       │ │instagram     │
│              │ │              │ │strategy      │ │poster        │
└──────────────┘ └──────────────┘ └──────────────┘ └──────────────┘
         │              │              │              │
         └──────────────┴──────────────┴──────────────┘
                              ▼
                    ┌──────────────────┐
                    │   database.py    │
                    │  (Persistence)   │
                    └──────────────────┘
```

## Module Responsibilities

### 1. database.py
**Purpose**: Data persistence and retrieval

**Responsibilities**:
- Store post history and metrics
- Track trends and their usage
- Prevent duplicate content
- Rate limiting tracking
- Analytics data aggregation

**Key Methods**:
- `save_post()` - Store new post
- `update_post_metrics()` - Update engagement data
- `get_recent_posts()` - Retrieve post history
- `is_content_duplicate()` - Check for duplicates

### 2. trend_detector.py
**Purpose**: Identify and score trending topics

**Responsibilities**:
- Fetch trends from multiple sources (Twitter, Instagram)
- Score trends by relevance to niche
- Filter trends by volume and recency
- Generate relevant hashtags

**Key Methods**:
- `detect_trends()` - Main trend detection
- `_calculate_relevance()` - Score trend relevance
- `get_trending_hashtags()` - Generate hashtags
- `is_trend_overused()` - Prevent repetition

**Logic Flow**:
```
1. Fetch trends from sources
   ├─ Twitter API
   └─ Instagram Explore
2. Calculate relevance scores
   └─ Keyword matching with niche
3. Filter by threshold
   ├─ Min volume
   └─ Min relevance
4. Save to database
```

### 3. content_generator.py
**Purpose**: AI-powered content creation

**Responsibilities**:
- Generate captions using GPT-4
- Generate images using DALL-E
- Validate content quality
- Prevent duplicate content

**Key Methods**:
- `generate_content()` - Main generation orchestration
- `_generate_caption()` - AI caption creation
- `_generate_image()` - AI image creation
- `validate_content()` - Quality checks

**Logic Flow**:
```
1. Generate caption (GPT-4)
   ├─ Topic + tone + requirements
   └─ Add hashtags if configured
2. Check for duplicates
   └─ Hash-based detection
3. Generate image (DALL-E)
   ├─ Topic + style requirements
   └─ Resize to Instagram format
4. Validate output
   └─ Content quality checks
```

### 4. content_strategy.py
**Purpose**: Intelligent decision-making about what to post

**Responsibilities**:
- Select best trend to post about
- Ensure content diversity
- Optimize posting timing
- Learn from historical performance

**Key Methods**:
- `select_next_post_topic()` - Choose topic
- `should_post_now()` - Timing optimization
- `_score_trends()` - Multi-factor trend scoring
- `_filter_for_diversity()` - Prevent repetition

**Scoring Algorithm**:
```
Final Score = (Relevance × 0.4) +
              (Volume × 0.3) +
              (Recency × 0.15) +
              (Historical Performance × 0.15)
```

### 5. instagram_poster.py
**Purpose**: Instagram API integration

**Responsibilities**:
- Instagram authentication
- Post publishing
- Metrics retrieval
- Rate limiting enforcement

**Key Methods**:
- `login()` - Authenticate with Instagram
- `post()` - Publish content
- `get_post_metrics()` - Fetch engagement data
- `_check_rate_limits()` - Enforce limits

**Safety Features**:
- Session persistence (reduces login frequency)
- Retry logic with exponential backoff
- Rate limit tracking
- Error handling for Instagram API issues

### 6. analytics.py
**Purpose**: Performance tracking and insights

**Responsibilities**:
- Update post engagement metrics
- Analyze performance trends
- Identify best posting times
- Generate recommendations

**Key Methods**:
- `update_post_metrics()` - Fetch latest data
- `generate_insights()` - Analyze performance
- `_find_best_posting_times()` - Time optimization
- `_analyze_top_topics()` - Topic analysis

**Insights Generated**:
- Overall performance (likes, comments, reach)
- Best posting times by engagement
- Top performing topics
- Engagement trend direction
- Actionable recommendations

### 7. scheduler.py
**Purpose**: Orchestration and automation

**Responsibilities**:
- Coordinate all modules
- Schedule tasks (posting, analytics, cleanup)
- Handle errors gracefully
- Manage application lifecycle

**Key Methods**:
- `start()` - Start scheduled automation
- `run_once()` - Single workflow execution
- `_posting_job()` - Main posting workflow
- `_analytics_job()` - Analytics updates

**Workflow**:
```
Every 6 hours:
  └─ Detect and save trends

At optimal times:
  1. Check if should post now
  2. Select best trend topic
  3. Generate hashtags
  4. Generate content (image + caption)
  5. Validate content
  6. Post to Instagram
  7. Save to database
  8. Mark trend as used

Daily:
  └─ Update analytics and generate insights

Weekly:
  └─ Clean up old data
```

## Data Flow

### Posting Workflow
```
Scheduler
   │
   ├─> Content Strategy: should_post_now()?
   │                    └─> Check: time, daily limit, gaps
   │
   ├─> Content Strategy: select_next_post_topic()
   │                    ├─> Get unused trends from DB
   │                    ├─> Filter for diversity
   │                    ├─> Score by multiple factors
   │                    └─> Return best trend
   │
   ├─> Trend Detector: get_trending_hashtags()
   │                  └─> Generate relevant hashtags
   │
   ├─> Content Generator: generate_content()
   │                      ├─> Generate caption (OpenAI)
   │                      ├─> Check duplicates (DB)
   │                      ├─> Generate image (DALL-E)
   │                      └─> Validate content
   │
   ├─> Instagram Poster: post()
   │                    ├─> Check rate limits (DB)
   │                    ├─> Upload to Instagram
   │                    └─> Return post ID
   │
   └─> Database: save_post()
              └─> Store post data and metrics
```

## Database Schema

### posts
- Post history and engagement metrics
- Used for analytics and learning

### trends
- Detected trends and relevance scores
- Prevents reusing trends

### content_history
- Content hashes for duplicate detection
- Ensures content diversity

### analytics_snapshots
- Periodic performance snapshots
- Historical trend analysis

### rate_limits
- Action timestamps
- Enforces Instagram limits

## Configuration System

Configuration is split into two layers:

1. **Environment Variables** (`.env`): Secrets and credentials
2. **Config File** (`config.yaml`): Application settings

This separation allows:
- Version control of settings without exposing secrets
- Easy deployment to different environments
- Clear separation of concerns

## Error Handling Strategy

1. **Module Level**: Each module handles its own errors gracefully
2. **Logging**: Comprehensive logging at all levels
3. **Retries**: Automatic retries with backoff for transient failures
4. **Graceful Degradation**: System continues even if one component fails
5. **User Feedback**: Clear error messages and status updates

## Extensibility Points

### Adding New Trend Sources
Implement in `trend_detector.py`:
```python
def _get_new_source_trends(self):
    # Fetch trends from new source
    # Return list of trend dicts
    pass
```

### Custom Content Generators
Extend `content_generator.py`:
```python
def _generate_video(self, topic):
    # Generate video content
    pass
```

### Additional Analytics
Extend `analytics.py`:
```python
def _analyze_follower_growth(self):
    # Track follower count over time
    pass
```

## Performance Considerations

1. **Database**: SQLite is sufficient for single-instance deployment
2. **Rate Limiting**: Built-in to prevent API bans
3. **Content Caching**: Generated content is stored locally
4. **Session Persistence**: Reduces login frequency
5. **Async Potential**: Could be enhanced with async/await for better performance

## Security Considerations

1. **Credentials**: Never committed to version control
2. **Rate Limiting**: Prevents account suspension
3. **Content Validation**: Ensures quality before posting
4. **Error Handling**: No sensitive data in logs
5. **Session Files**: Gitignored and stored locally
