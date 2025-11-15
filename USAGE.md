# Usage Guide

## Quick Start

### 1. Installation

```bash
# Install Python dependencies
pip install -r requirements.txt

# Copy environment template
cp .env.example .env
```

### 2. Configuration

Edit `.env` with your credentials:
```bash
INSTAGRAM_USERNAME=your_username
INSTAGRAM_PASSWORD=your_password
OPENAI_API_KEY=sk-your-openai-key
```

Edit `config/config.yaml` to customize:
- Your niche and target audience
- Posting schedule and frequency
- Content style preferences
- Safety settings

### 3. Running the Application

#### Test Instagram Connection
```bash
python main.py --mode test
```

#### Run Once (Single Post)
```bash
python main.py --mode once
```

#### View Analytics
```bash
python main.py --mode analytics
```

#### Start Continuous Automation
```bash
python main.py --mode run
```

## Operating Modes

### `--mode test`
Tests Instagram connection without posting anything. Use this first to verify your credentials work.

### `--mode once`
Runs the full posting workflow once:
1. Detects trends
2. Selects best topic
3. Generates content (image + caption)
4. Posts to Instagram (if manual approval enabled, will ask for confirmation)

### `--mode analytics`
Generates and displays analytics report:
- Overall performance metrics
- Best posting times
- Top performing topics
- Engagement trends
- Recommendations

### `--mode run`
Starts continuous automated posting:
- Runs on configured schedule
- Detects trends every 6 hours
- Attempts posting at optimal times
- Updates analytics daily

## Configuration Guide

### Niche Settings
```yaml
niche:
  keywords: ["fitness", "wellness"]  # Topics relevant to your brand
  target_audience: "health-conscious millennials"
  description: "Fitness content for busy professionals"
```

### Posting Schedule
```yaml
posting:
  frequency_per_day: 2  # Max posts per day
  optimal_times:
    - "09:00"  # Morning
    - "19:00"  # Evening
```

### Content Style
```yaml
content:
  image:
    style: "modern, minimalist, professional"
  caption:
    tone: "motivational, friendly, informative"
    include_hashtags: true
    max_hashtags: 15
```

### Safety Settings
```yaml
safety:
  max_posts_per_day: 3
  manual_approval: false  # Set true for testing
```

## Best Practices

### Starting Out
1. **Test Mode First**: Always run `--mode test` to verify credentials
2. **Enable Manual Approval**: Set `manual_approval: true` in config
3. **Run Once**: Use `--mode once` to see the full workflow
4. **Review Output**: Check generated content in `generated_content/` folder
5. **Monitor Logs**: Watch `logs/instagram_automation.log` for issues

### Going Live
1. **Disable Manual Approval**: Set `manual_approval: false`
2. **Start Small**: Set `frequency_per_day: 1` initially
3. **Monitor Daily**: Check analytics regularly
4. **Iterate**: Adjust config based on analytics insights

### Safety Tips
- **Rate Limiting**: Don't exceed Instagram's limits (max 3 posts/day is safe)
- **Content Quality**: Manually review first few posts
- **Authentic Engagement**: Complement automation with genuine interaction
- **Account Age**: Newer accounts should post less frequently

## Troubleshooting

### Login Failed
- Check credentials in `.env`
- Instagram might require 2FA (not currently supported - disable 2FA)
- Try logging in manually to Instagram first

### Content Generation Failed
- Verify OpenAI API key is valid
- Check API usage limits/billing
- Review logs for specific errors

### No Trends Found
- Adjust `relevance_threshold` in config (lower = more permissive)
- Check `min_volume` setting (lower = include smaller trends)
- Verify your niche keywords are not too narrow

### Posts Not Being Created
- Check `should_post_now()` logic - might not be optimal time
- Verify daily post limit not reached
- Check logs for errors

## Advanced Usage

### Custom Trend Sources
Modify `src/trend_detector.py` to add custom trend sources:
```python
def _get_custom_trends(self):
    # Add your custom trend detection logic
    pass
```

### Custom Content Validation
Modify `src/content_generator.py` to add custom validation:
```python
def validate_content(self, content):
    # Add custom validation rules
    pass
```

### Webhooks/Notifications
Add notification logic in `src/scheduler.py`:
```python
def _posting_job(self):
    # After successful post
    self._send_notification(post_id)
```

## Monitoring

### Logs
- Location: `logs/instagram_automation.log`
- Rotate logs regularly to manage disk space

### Database
- Location: `instagram_automation.db`
- View with: `sqlite3 instagram_automation.db`
- Backup regularly for data safety

### Analytics
Run analytics mode regularly to track:
- Engagement trends
- Best posting times
- Top performing topics

## Support

For issues, check:
1. Logs in `logs/` directory
2. Database state: `sqlite3 instagram_automation.db`
3. Configuration: `config/config.yaml`
4. Environment: `.env` (credentials)
