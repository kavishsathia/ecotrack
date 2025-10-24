#!/usr/bin/env python3
"""
Life App Telegram Bot - Product Lifecycle Tracking

This bot allows users to track their product lifecycle events by sending
images and text descriptions. The bot identifies products and creates
lifecycle steps in the Life app.
"""

import os
import logging
import asyncio
import aiohttp
import base64
import json
from io import BytesIO
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta

from telegram import Update, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes,
    ConversationHandler
)
from telegram.constants import ParseMode
from openai import AsyncOpenAI

# Load environment variables
from dotenv import load_dotenv
load_dotenv()

# Configure logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# Bot configuration
BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
print(BOT_TOKEN)
API_BASE_URL = os.getenv('LIFE_APP_API_URL', 'https://localhost:3000/api')
BOT_SECRET = os.getenv('TELEGRAM_BOT_SECRET')
OPENAI_API_KEY = os.getenv('OPENAI_API_KEY')

# Conversation states
WAITING_FOR_EVENT = 1
WAITING_FOR_IMAGE = 2
WAITING_FOR_DESCRIPTION = 3

# Conversation history manager
class ConversationHistoryManager:
    """Manages conversation history for each user"""
    def __init__(self, max_history_per_user=20, history_ttl_hours=24):
        self.conversations = {}  # {user_id: [messages]}
        self.last_activity = {}  # {user_id: timestamp}
        self.max_history_per_user = max_history_per_user
        self.history_ttl = timedelta(hours=history_ttl_hours)

    def add_message(self, user_id: int, role: str, content: str):
        """Add a message to user's conversation history"""
        # Clean expired histories
        self._cleanup_expired_histories()

        if user_id not in self.conversations:
            self.conversations[user_id] = []

        self.conversations[user_id].append({
            "role": role,
            "content": content
        })

        # Keep only last N messages
        if len(self.conversations[user_id]) > self.max_history_per_user:
            self.conversations[user_id] = self.conversations[user_id][-self.max_history_per_user:]

        self.last_activity[user_id] = datetime.now()

    def get_history(self, user_id: int) -> List[Dict[str, str]]:
        """Get conversation history for a user"""
        return self.conversations.get(user_id, [])

    def clear_history(self, user_id: int):
        """Clear conversation history for a user"""
        if user_id in self.conversations:
            del self.conversations[user_id]
        if user_id in self.last_activity:
            del self.last_activity[user_id]

    def _cleanup_expired_histories(self):
        """Remove expired conversation histories"""
        now = datetime.now()
        expired_users = [
            user_id for user_id, last_time in self.last_activity.items()
            if now - last_time > self.history_ttl
        ]
        for user_id in expired_users:
            self.clear_history(user_id)


class LifeBot:
    def __init__(self):
        self.app = Application.builder().token(BOT_TOKEN).build()
        self.openai_client = AsyncOpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None
        self.conversation_history = ConversationHistoryManager()
        self.setup_handlers()

    def setup_handlers(self):
        """Set up bot command and message handlers"""

        # Commands
        self.app.add_handler(CommandHandler("start", self.start_command))
        self.app.add_handler(CommandHandler("help", self.help_command))
        self.app.add_handler(CommandHandler("link", self.link_command))
        self.app.add_handler(CommandHandler("status", self.status_command))
        self.app.add_handler(CommandHandler("products", self.products_command))
        self.app.add_handler(CommandHandler("clear", self.clear_history_command))

        # Message handlers - photos and text (conversational mode)
        self.app.add_handler(MessageHandler(filters.PHOTO, self.handle_message_with_photo))
        self.app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_conversational_message))

        # Error handler
        self.app.add_error_handler(self.error_handler)

    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /start command"""
        user = update.effective_user
        self.conversation_history.clear_history(user.id)

        welcome_message = f"""
🌱 *Welcome to Life App Lifecycle Tracker!*

Hi {user.first_name}! I'm your conversational assistant for tracking product lifecycle events.

*What I can do:*
💬 Have natural conversations about your products
📸 Analyze product photos
📝 Track lifecycle events (broken, repaired, sold, etc.)
🔗 Connect with your Life app account
📊 Track sustainability metrics
❓ Answer questions about eco-friendly practices

*To get started:*
1. Link your account: /link
2. Just chat with me naturally!
3. Tell me about your products or ask questions
4. I'll help track events automatically

*Commands:*
/help - Show help message
/link - Link your Telegram to Life app
/status - Check your account status
/products - See your tracked products
/clear - Clear conversation history

Ready to chat? Ask me anything or tell me about your products! 💚
        """

        await update.message.reply_text(
            welcome_message,
            parse_mode=ParseMode.MARKDOWN
        )

        # Add welcome to conversation history
        self.conversation_history.add_message(user.id, "assistant", welcome_message)

    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /help command"""
        help_text = """
🤖 *Life App Bot Help*

*I'm a conversational AI assistant!*

Just chat with me naturally - I can:
💬 Answer questions about sustainability
📸 Analyze product photos
📝 Track lifecycle events automatically
💡 Give tips on product care
🌱 Help you live more eco-friendly

*Example conversations:*
"My laptop is broken" → I'll detect and track it
"How can I extend my phone's battery life?" → I'll give tips
📸 + "Fixed my headphones" → Auto-tracked
"What's the most eco-friendly way to dispose of batteries?" → I'll explain

*Supported events (auto-detected):*
🔴 Malfunction, broken, stopped working
🔧 Repaired, fixed, serviced
🛒 Purchased, bought, acquired
♻️ Recycled, disposed, thrown away
🎁 Sold, gifted, donated
⬆️ Upgraded, modified, improved
🧽 Cleaned, maintained
✅ Working well, no issues

*Commands:*
/start - Welcome message
/help - This help
/link - Link account
/status - Account status
/products - Your products
/clear - Clear conversation history

Just talk to me naturally - I'm here to help! 💚
        """

        await update.message.reply_text(
            help_text,
            parse_mode=ParseMode.MARKDOWN
        )

    async def link_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /link command - provides instructions for linking account"""
        user = update.effective_user
        telegram_id = str(user.id)
        username = user.username or "No username"

        link_message = f"""
🔗 *Link Your Life App Account*

To connect this Telegram account with your Life app:

*Your Telegram Info:*
• ID: `{telegram_id}`
• Username: @{username}
• Name: {user.first_name} {user.last_name or ""}

*Steps to link:*
1. Open the Life app on your browser
2. Go to Settings → Telegram Integration
3. Enter your Telegram ID: `{telegram_id}`
4. Click "Link Account"
5. Return here and use /status to verify

*Why link?*
✅ Track lifecycle events automatically
✅ Match products from your tracking list
✅ Sync data with your Life app dashboard
✅ Get personalized insights

Once linked, just send photos + descriptions! 📸
        """

        await update.message.reply_text(
            link_message,
            parse_mode=ParseMode.MARKDOWN
        )

    async def status_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Check user's account linking status"""
        user = update.effective_user
        telegram_id = str(user.id)

        # Check if user is linked by making API call
        status_info = await self.check_user_status(telegram_id)

        if status_info['linked']:
            status_message = f"""
✅ *Account Status: Linked*

*Your Info:*
• Telegram ID: `{telegram_id}`
• Life App User: {status_info['name']}
• Tracked Products: {status_info['tracked_count']}
• Linked Since: {status_info['linked_date']}

*Recent Activity:*
{status_info['recent_activity']}

🎉 You're all set! Send me photos to track events.
            """
        else:
            status_message = f"""
❌ *Account Status: Not Linked*

Your Telegram account is not yet connected to the Life app.

*To link your account:*
1. Use /link for instructions
2. Go to Life app → Settings → Telegram
3. Enter your ID: `{telegram_id}`

Need help? Check /help for more info!
            """

        await update.message.reply_text(
            status_message,
            parse_mode=ParseMode.MARKDOWN
        )

    async def products_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show user's tracked products"""
        user = update.effective_user
        telegram_id = str(user.id)

        products_info = await self.get_user_products(telegram_id)

        if not products_info['linked']:
            await update.message.reply_text(
                "❌ Account not linked. Use /link to connect your account first!",
                parse_mode=ParseMode.MARKDOWN
            )
            return

        if products_info['products']:
            products_list = "\n".join([
                f"• {p['name']} (Score: {p['ecoScore']}/100)"
                for p in products_info['products']
            ])

            products_message = f"""
📦 *Your Tracked Products*

{products_list}

*Total Products:* {len(products_info['products'])}
*Average Eco Score:* {products_info['avg_score']}/100

💡 Send me photos of these products with descriptions to track lifecycle events!
            """
        else:
            products_message = """
📦 *No Products Tracked Yet*

You haven't tracked any products in the Life app yet.

*To start tracking:*
1. Visit Life app in your browser
2. Use the browser extension or manual tracking
3. Come back here to report lifecycle events!

🌱 Start your sustainability journey today!
            """

        await update.message.reply_text(
            products_message,
            parse_mode=ParseMode.MARKDOWN
        )

    async def clear_history_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Clear conversation history"""
        user = update.effective_user
        self.conversation_history.clear_history(user.id)
        await update.message.reply_text(
            "🗑️ Conversation history cleared! Starting fresh. How can I help you?",
            parse_mode=ParseMode.MARKDOWN
        )

    async def handle_conversational_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle conversational text messages using OpenAI"""
        user = update.effective_user
        user_message = update.message.text

        # Add user message to history
        self.conversation_history.add_message(user.id, "user", user_message)

        # Check if OpenAI is available
        if not self.openai_client:
            await update.message.reply_text(
                "⚠️ Conversational mode is not available. OpenAI API key not configured.\n" +
                "Please set OPENAI_API_KEY in your environment variables."
            )
            return

        # Show typing indicator
        await update.message.chat.send_action("typing")

        try:
            # Analyze message intent
            intent_analysis = await self.analyze_message_intent(user.id, user_message)

            # If it's a lifecycle event, process it accordingly
            if intent_analysis.get('is_lifecycle_event', False) and intent_analysis.get('confidence', 0) > 0.7:
                # Check if user is linked
                telegram_id = str(user.id)
                status_info = await self.check_user_status(telegram_id)

                if status_info['linked']:
                    # Process as lifecycle event
                    await self.process_conversational_lifecycle_event(
                        update, context, user_message, intent_analysis
                    )
                    return
                else:
                    # User not linked, inform them
                    response = (
                        "I detected you're trying to track a product event, but your account isn't linked yet. "
                        "Use /link to connect your Life app account first!\n\n"
                        "Meanwhile, I can still chat with you about eco-friendly practices and product care. "
                        "What would you like to know?"
                    )
            else:
                # Get conversational response from OpenAI
                response = await self.get_ai_response(user.id, user_message)

            # Add assistant response to history
            self.conversation_history.add_message(user.id, "assistant", response)

            # Send response
            await update.message.reply_text(response, parse_mode=ParseMode.MARKDOWN)

        except Exception as e:
            logger.error(f"Error in conversational handler: {e}")
            await update.message.reply_text(
                "Sorry, I encountered an error. Please try again or use /help for assistance."
            )

    async def handle_message_with_photo(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle messages with photos in conversational context"""
        user = update.effective_user
        telegram_id = str(user.id)
        caption = update.message.caption or "I sent you a photo"

        # Add to conversation history
        self.conversation_history.add_message(
            user.id, "user", f"[Photo] {caption}"
        )

        # Check if user is linked
        status_info = await self.check_user_status(telegram_id)

        if not status_info['linked']:
            response = (
                "📸 I see you sent a photo! To track product lifecycle events, "
                "you need to link your account first using /link.\n\n"
                "Once linked, I can analyze your photos and track events automatically!"
            )
            await update.message.reply_text(response)
            return

        # Show processing message
        processing_msg = await update.message.reply_text(
            "📸 Analyzing your photo and processing the event..."
        )

        try:
            # Get photo data
            photo = update.message.photo[-1]
            image_data = await self.get_photo_data(context, photo.file_id)

            # Process as lifecycle event
            result = await self.send_to_api(telegram_id, caption, image_data)

            if result and result.get('success', False):
                success_message = f"""
✅ *Event Recorded!*

*Product:* {result['matchedProduct']['name']}
*Event:* {result['lifecycleStep']['title']}
*Confidence:* {result['matchInfo']['confidence']}%

{result['matchInfo']['message']}

💬 Feel free to ask me anything about this product or your sustainability journey!
                """
                await processing_msg.edit_text(
                    success_message,
                    parse_mode=ParseMode.MARKDOWN
                )

                # Add to conversation history
                self.conversation_history.add_message(user.id, "assistant", success_message)
            else:
                error_message = f"❌ {result.get('message', result.get('error', 'Failed to process event'))}"
                await processing_msg.edit_text(error_message)

        except Exception as e:
            logger.error(f"Error processing photo: {e}")
            try:
                await processing_msg.edit_text(
                    "❌ Sorry, I couldn't process your photo. Please try again."
                )
            except:
                await update.message.reply_text(
                    "❌ Sorry, I couldn't process your photo. Please try again."
                )

    async def get_ai_response(self, user_id: int, user_message: str) -> str:
        """Get conversational response from OpenAI"""
        try:
            # Get conversation history
            history = self.conversation_history.get_history(user_id)

            # System prompt for the bot
            system_prompt = """You are a friendly and knowledgeable assistant for the Life App,
a sustainability-focused product lifecycle tracking application. Your role is to:

1. Have natural, helpful conversations with users about their products
2. Answer questions about eco-friendly practices, sustainability, and product care
3. Help users understand product lifecycle tracking
4. Provide tips on extending product lifespan
5. Encourage sustainable consumption habits
6. Be warm, supportive, and informative

Keep responses concise (2-3 paragraphs max) and engaging. Use emojis occasionally to be friendly.
If users mention product issues or events, acknowledge them conversationally and remind them
that their events are being tracked in the Life app."""

            # Build messages for OpenAI
            messages = [{"role": "system", "content": system_prompt}]

            # Add conversation history (last 10 messages to keep context manageable)
            messages.extend(history[-10:])

            # Get response from OpenAI
            response = await self.openai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=messages,
                max_tokens=500,
                temperature=0.7,
            )

            return response.choices[0].message.content.strip()

        except Exception as e:
            logger.error(f"Error getting AI response: {e}")
            return "I'm having trouble processing that right now. Could you try again?"

    async def analyze_message_intent(self, user_id: int, user_message: str) -> Dict[str, Any]:
        """Analyze if message indicates a lifecycle event"""
        try:
            analysis_prompt = f"""Analyze this user message and determine if it's describing a product lifecycle event.

User message: "{user_message}"

Respond with a JSON object containing:
{{
  "is_lifecycle_event": true/false,
  "confidence": 0.0-1.0,
  "event_type": "malfunction|repair|purchase|disposal|recycled|sold|gifted|upgrade|maintenance|working_well|null",
  "product_mentioned": "product name or null"
}}

Lifecycle event indicators: broken, fixed, bought, sold, recycled, disposed, repaired, not working,
malfunction, working well, upgraded, maintained, cleaned, etc.

Only respond with the JSON object, no other text."""

            response = await self.openai_client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[{"role": "user", "content": analysis_prompt}],
                max_tokens=150,
                temperature=0.3,
            )

            content = response.choices[0].message.content.strip()

            # Extract JSON from response
            json_match = content[content.find('{'):content.rfind('}')+1]
            return json.loads(json_match)

        except Exception as e:
            logger.error(f"Error analyzing intent: {e}")
            return {"is_lifecycle_event": False, "confidence": 0.0}

    async def process_conversational_lifecycle_event(
        self,
        update: Update,
        context: ContextTypes.DEFAULT_TYPE,
        user_message: str,
        intent_analysis: Dict[str, Any]
    ):
        """Process a lifecycle event detected from conversation"""
        user = update.effective_user
        telegram_id = str(user.id)

        # Show processing message
        processing_msg = await update.message.reply_text(
            "🔄 I detected a lifecycle event! Let me record that for you..."
        )

        try:
            # Send to API (without image)
            result = await self.send_to_api(telegram_id, user_message, None)

            if result and result.get('success', False):
                success_message = f"""
✅ *Event Recorded!*

*Product:* {result['matchedProduct']['name']}
*Event:* {result['lifecycleStep']['title']}
*Confidence:* {result['matchInfo']['confidence']}%

{result['matchInfo']['message']}

💬 Is there anything else you'd like to know or track?
                """
                await processing_msg.edit_text(
                    success_message,
                    parse_mode=ParseMode.MARKDOWN
                )

                # Add to conversation history
                self.conversation_history.add_message(user.id, "assistant", success_message)
            else:
                error_message = f"❌ {result.get('message', result.get('error', 'Could not process the event'))}"
                await processing_msg.edit_text(error_message)

        except Exception as e:
            logger.error(f"Error processing conversational lifecycle event: {e}")
            await processing_msg.edit_text(
                "❌ I had trouble recording that event. Could you try describing it differently?"
            )


    async def get_photo_data(self, context: ContextTypes.DEFAULT_TYPE, file_id: str) -> Optional[str]:
        """Download photo and convert to base64"""
        try:
            file = await context.bot.get_file(file_id)
            photo_bytes = await file.download_as_bytearray()

            # Convert to base64
            photo_base64 = base64.b64encode(photo_bytes).decode('utf-8')
            return f"data:image/jpeg;base64,{photo_base64}"

        except Exception as e:
            logger.error(f"Error downloading photo: {e}")
            return None

    async def send_to_api(self, telegram_id: str, text: str, image_data: Optional[str]) -> Dict[str, Any]:
        """Send lifecycle event to Life app API"""
        payload = {
            "telegramId": telegram_id,
            "text": text,
            "botToken": BOT_SECRET,
            "timestamp": int(asyncio.get_event_loop().time())
        }

        if image_data:
            payload["imageBase64"] = image_data

        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{API_BASE_URL}/lifecycle/telegram-event",
                json=payload,
                headers={"Content-Type": "application/json"}
            ) as response:
                print(await response.json())
                return await response.json()

    async def check_user_status(self, telegram_id: str) -> Dict[str, Any]:
        """Check if user is linked and get account info"""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"{API_BASE_URL}/telegram/status",
                    params={"telegramId": telegram_id}
                ) as response:
                    data = await response.json()

                    if data.get('linked'):
                        return {
                            "linked": True,
                            "name": data['user']['name'] or 'Unknown',
                            "tracked_count": data['stats']['trackedProducts'],
                            "linked_date": data['user']['linkedAt'],
                            "recent_activity": self.format_recent_activity(data.get('recentActivity', []))
                        }
                    else:
                        return {
                            "linked": False,
                            "name": "Unknown",
                            "tracked_count": 0,
                            "linked_date": "Not linked",
                            "recent_activity": "No recent activity"
                        }
        except Exception as e:
            logger.error(f"Error checking user status: {e}")
            return {
                "linked": False,
                "name": "Unknown",
                "tracked_count": 0,
                "linked_date": "Error checking status",
                "recent_activity": "Unable to fetch activity"
            }

    async def get_user_products(self, telegram_id: str) -> Dict[str, Any]:
        """Get user's tracked products"""
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(
                    f"{API_BASE_URL}/telegram/products",
                    params={"telegramId": telegram_id}
                ) as response:
                    data = await response.json()

                    if data.get('linked'):
                        return {
                            "linked": True,
                            # Limit to first 10
                            "products": data['products'][:10],
                            "avg_score": data['stats']['avgEcoScore']
                        }
                    else:
                        return {
                            "linked": False,
                            "products": [],
                            "avg_score": 0
                        }
        except Exception as e:
            logger.error(f"Error fetching user products: {e}")
            return {
                "linked": False,
                "products": [],
                "avg_score": 0
            }

    def format_recent_activity(self, activities: list) -> str:
        """Format recent activity for display"""
        if not activities:
            return "No recent activity"

        activity_lines = []
        for activity in activities[:3]:  # Show only last 3
            icon = activity.get('stepIcon', '📝')
            product = activity.get('productName', 'Product')
            event = activity.get('stepLabel', 'Event')
            activity_lines.append(f"{icon} {event}: {product}")

        return "\n".join(activity_lines)

    async def error_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle errors"""
        logger.error(f"Exception while handling an update: {context.error}")

        if update and update.effective_message:
            await update.effective_message.reply_text(
                "❌ Sorry, something went wrong. Please try again or contact support."
            )

    def run(self):
        """Start the bot"""
        logger.info("Starting Life App Telegram Bot...")
        self.app.run_polling()


def main():
    """Main entry point"""
    if not BOT_TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN not found in environment variables")
        return

    if not BOT_SECRET:
        logger.error("TELEGRAM_BOT_SECRET not found in environment variables")
        return

    bot = LifeBot()
    bot.run()


if __name__ == "__main__":
    main()
