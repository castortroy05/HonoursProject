"""
AI-powered content generation module.
Creates images and captions tailored to trends and niche.
"""

import os
import logging
import hashlib
from typing import Dict, Optional, Tuple
from datetime import datetime
from pathlib import Path
from openai import OpenAI
from PIL import Image
import io
import requests

logger = logging.getLogger(__name__)


class ContentGenerator:
    """Generates AI-powered images and captions for Instagram posts."""

    def __init__(self, config: Dict, database):
        self.config = config
        self.db = database
        self.client = OpenAI(api_key=os.getenv('OPENAI_API_KEY'))
        self.output_dir = Path("generated_content")
        self.output_dir.mkdir(exist_ok=True)

        # Content settings from config
        self.image_style = config['content']['image']['style']
        self.image_size = config['content']['image']['size']
        self.caption_tone = config['content']['caption']['tone']
        self.max_caption_length = config['content']['caption']['max_length']
        self.include_hashtags = config['content']['caption']['include_hashtags']
        self.max_hashtags = config['content']['caption']['max_hashtags']
        self.include_cta = config['content']['caption']['include_cta']
        self.niche_description = config['niche']['description']

    def generate_content(
        self,
        trend_topic: str,
        hashtags: list
    ) -> Optional[Dict[str, str]]:
        """
        Generate complete content (image + caption) for a trend topic.
        Returns dict with 'image_path' and 'caption' or None if generation fails.
        """
        try:
            # Generate caption first (faster, check if it's good before image)
            caption = self._generate_caption(trend_topic, hashtags)

            if not caption:
                logger.error("Failed to generate caption")
                return None

            # Check for duplicate content
            content_hash = self._hash_content(caption)
            if self.db.is_content_duplicate(content_hash):
                logger.warning(f"Duplicate content detected for topic: {trend_topic}")
                return None

            # Generate image
            image_path = self._generate_image(trend_topic)

            if not image_path:
                logger.error("Failed to generate image")
                return None

            # Save content hash
            self.db.save_content_hash(
                content_hash,
                trend_topic,
                caption[:100]
            )

            logger.info(f"Content generated successfully for: {trend_topic}")

            return {
                'image_path': str(image_path),
                'caption': caption,
                'trend_topic': trend_topic,
                'hashtags': hashtags
            }

        except Exception as e:
            logger.error(f"Error generating content: {e}")
            return None

    def _generate_caption(self, trend_topic: str, hashtags: list) -> Optional[str]:
        """
        Generate an engaging Instagram caption using GPT.
        """
        try:
            # Build the prompt
            system_prompt = f"""You are a social media content creator specializing in {self.niche_description}.
Your writing style is: {self.caption_tone}.
Create engaging Instagram captions that resonate with the target audience."""

            hashtag_str = ' '.join(hashtags[:self.max_hashtags]) if self.include_hashtags else ''

            user_prompt = f"""Create an Instagram caption about: {trend_topic}

Requirements:
- Maximum {self.max_caption_length} characters
- Tone: {self.caption_tone}
- Make it engaging and authentic
- {"Include a call-to-action (CTA)" if self.include_cta else "No call-to-action needed"}
- DO NOT include hashtags in the caption text (they'll be added separately)
- Use emojis sparingly and naturally
- Hook readers in the first line

The caption should feel genuine, not overly promotional."""

            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                max_tokens=500,
                temperature=0.8  # More creative
            )

            caption = response.choices[0].message.content.strip()

            # Add hashtags if configured
            if self.include_hashtags and hashtags:
                caption += f"\n\n{hashtag_str}"

            logger.debug(f"Caption generated: {caption[:50]}...")
            return caption

        except Exception as e:
            logger.error(f"Error generating caption with OpenAI: {e}")
            return None

    def _generate_image(self, trend_topic: str) -> Optional[Path]:
        """
        Generate an image using DALL-E based on the trend topic.
        """
        try:
            # Create a detailed image prompt
            image_prompt = f"""{trend_topic} - {self.image_style}.
High-quality, professional, Instagram-worthy photo.
Style: {self.niche_description}.
No text or watermarks in the image."""

            logger.info(f"Generating image with DALL-E: {image_prompt[:100]}...")

            response = self.client.images.generate(
                model="dall-e-3",
                prompt=image_prompt,
                size="1024x1024",  # DALL-E 3 standard size
                quality="standard",
                n=1
            )

            image_url = response.data[0].url

            # Download and save the image
            image_response = requests.get(image_url)
            image_response.raise_for_status()

            # Generate unique filename
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            safe_topic = "".join(c for c in trend_topic if c.isalnum() or c in (' ', '-', '_'))[:30]
            filename = f"{timestamp}_{safe_topic.replace(' ', '_')}.png"
            image_path = self.output_dir / filename

            # Save image
            with open(image_path, 'wb') as f:
                f.write(image_response.content)

            # Resize to Instagram's preferred size if needed
            self._resize_image(image_path, self.image_size)

            logger.info(f"Image saved to: {image_path}")
            return image_path

        except Exception as e:
            logger.error(f"Error generating image with DALL-E: {e}")
            return None

    def _resize_image(self, image_path: Path, target_size: str):
        """
        Resize image to Instagram's optimal dimensions.
        Format: "1080x1080" (square)
        """
        try:
            width, height = map(int, target_size.split('x'))

            img = Image.open(image_path)

            # Only resize if necessary
            if img.size != (width, height):
                img = img.resize((width, height), Image.Resampling.LANCZOS)
                img.save(image_path, quality=95, optimize=True)
                logger.debug(f"Image resized to {width}x{height}")

        except Exception as e:
            logger.error(f"Error resizing image: {e}")

    def _hash_content(self, caption: str) -> str:
        """
        Create a hash of the caption to detect duplicates.
        Uses first 200 chars to allow for minor variations.
        """
        content_sample = caption[:200].lower()
        return hashlib.md5(content_sample.encode()).hexdigest()

    def validate_content(self, content: Dict) -> Tuple[bool, str]:
        """
        Validate generated content meets quality standards.
        Returns (is_valid, reason)
        """
        if not content:
            return False, "Content is None"

        if 'caption' not in content or not content['caption']:
            return False, "Missing or empty caption"

        if 'image_path' not in content or not content['image_path']:
            return False, "Missing or invalid image path"

        # Check image file exists
        if not Path(content['image_path']).exists():
            return False, "Image file does not exist"

        # Check caption length
        if len(content['caption']) > self.max_caption_length:
            return False, f"Caption too long ({len(content['caption'])} chars)"

        # Check caption is not too short
        if len(content['caption']) < 50:
            return False, "Caption too short (minimum 50 chars)"

        # All checks passed
        return True, "Content is valid"
