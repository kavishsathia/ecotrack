# Life App Telegram Bot

A conversational AI-powered Telegram bot that enables users to track product lifecycle events through natural conversations. The bot uses OpenAI's GPT models for intelligent conversations and computer vision to identify products, automatically creating lifecycle steps in the Life app.

## Features

- 💬 **Conversational AI**: Have natural conversations about products and sustainability using OpenAI
- 📸 **Photo Analysis**: Identify products from images using computer vision
- 🤖 **Intent Detection**: Automatically detect lifecycle events from natural conversation
- 🔗 **Account Linking**: Connect Telegram users to Life app accounts
- 📊 **Smart Matching**: Match products against user's tracking list using embeddings
- 🎯 **Event Classification**: Automatically categorize events (malfunction, repair, disposal, etc.)
- 🧠 **Conversation History**: Maintains context across multiple messages for natural dialogue
- 💡 **Sustainability Tips**: Provides eco-friendly advice and product care tips

## Supported Lifecycle Events

- 🔴 **Malfunction**: broken, not working, stopped working, failed
- 🔧 **Repair**: repaired, fixed, working again, serviced
- 🛒 **Purchase**: bought, purchased, acquired, new
- ♻️ **Disposal**: recycled, disposed, thrown away, discarded
- 🎁 **Transfer**: sold, gifted, donated, gave away
- ⬆️ **Upgrade**: upgraded, improved, enhanced, modified
- 🧽 **Maintenance**: cleaned, maintained, serviced
- ✅ **Status Update**: working well, no issues, excellent

## Setup Instructions

### 1. Create Telegram Bot

1. Message [@BotFather](https://t.me/botfather) on Telegram
2. Send `/newbot` and follow instructions
3. Get your bot token
4. Save the token for configuration

### 2. Install Dependencies

```bash
cd telegram-bot
pip install -r requirements.txt
```

### 3. Configure Environment

```bash
cp .env.example .env
# Edit .env with your configuration
```

Required environment variables:
- `TELEGRAM_BOT_TOKEN`: Your bot token from BotFather
- `TELEGRAM_BOT_SECRET`: Secret key for API authentication
- `LIFE_APP_API_URL`: URL of your Life app API (default: http://localhost:3000/api)
- `OPENAI_API_KEY`: Your OpenAI API key for conversational AI features

### 4. Run the Bot

```bash
python main.py
```

## Bot Commands

- `/start` - Welcome message and setup instructions
- `/help` - Detailed help and usage examples
- `/link` - Instructions for linking Telegram to Life app account
- `/status` - Check account linking status
- `/products` - View tracked products
- `/clear` - Clear conversation history and start fresh

## Usage Examples

### Conversational Mode
The bot now supports natural conversations! Just chat normally:

**General Questions:**
- "How can I extend my phone's battery life?" → Get sustainability tips
- "What's the most eco-friendly way to recycle electronics?" → Get advice
- "Tell me about sustainable shopping practices" → Learn about eco-friendly habits

**Lifecycle Tracking (Auto-detected):**
- "My laptop is broken" → Automatically detects and records malfunction
- "I just fixed my headphones" → Detects and records repair
- "I sold my phone yesterday" → Detects and records sale
- "My vacuum cleaner is working great!" → Records positive update

**With Photos:**
- 📸 + "This is my new coffee maker" → Analyzes photo and tracks purchase
- 📸 + "Screen is cracked" → Identifies product and records damage
- 📸 + "After cleaning it looks brand new!" → Tracks maintenance event

### Conversation Flow Example
```
You: Hi! I have a question about my laptop
Bot: Hello! I'd be happy to help with your laptop. What would you like to know?

You: It's been running slow lately
Bot: I detected a performance issue! I'll record that for your laptop...
     ✅ Event Recorded: Performance Issue - Your Laptop

     To help with the slowness, here are some tips:
     - Clear temporary files and cache
     - Check for background applications...

You: Thanks! How often should I clean it?
Bot: Great question! For optimal performance, I recommend...
```

## API Integration

The bot communicates with the Life app via the `/api/lifecycle/telegram-event` endpoint:

```json
{
  "telegramId": "123456789",
  "text": "My laptop is broken",
  "imageBase64": "data:image/jpeg;base64,/9j/4AAQ...",
  "botToken": "secret_key",
  "timestamp": 1640995200
}
```

Response includes:
- Identified product match
- Created lifecycle step
- Match confidence and reasoning

## Architecture

```
Telegram User → Bot → Conversational AI (OpenAI) → Intent Detection
                ↓
         Computer Vision → Product Matching → Life App API → Database
                ↓
         Conversation History Manager
```

1. **Input Processing**: Receive text/photo from user
2. **Conversation Management**: Maintain context and history for each user
3. **Intent Analysis**: Use OpenAI to detect if message is a lifecycle event or general query
4. **Conditional Processing**:
   - **General Conversation**: Generate helpful response using OpenAI GPT-4o-mini
   - **Lifecycle Event**: Analyze with computer vision, match products, create lifecycle step
5. **Image Analysis**: Use OpenAI Vision API to identify products (when photo provided)
6. **Product Matching**: Find best match from user's tracked products using embeddings
7. **Database Update**: Create lifecycle step in Life app database
8. **User Feedback**: Conversational response with event confirmation and follow-up

### Conversational AI Flow

1. User sends message → Added to conversation history
2. OpenAI analyzes intent (lifecycle event vs general query)
3. If lifecycle event (confidence > 70%):
   - Check if user is linked
   - Process event through Life app API
   - Return confirmation with conversational follow-up
4. If general query:
   - Generate response using GPT-4o-mini with conversation context
   - Provide helpful information about sustainability/products
   - Maintain natural dialogue flow

## Development

### Local Development

1. Ensure Life app is running on `localhost:3000`
2. Set `LIFE_APP_API_URL=http://localhost:3000/api`
3. Run bot: `python main.py`
4. Test with your Telegram account

### Production Deployment

Recommended platforms:
- **Railway**: Simple deployment with environment variables
- **Heroku**: Free tier available
- **DigitalOcean**: App Platform
- **AWS**: Lambda + API Gateway

### Environment Variables

```bash
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_BOT_SECRET=your_secret_key
LIFE_APP_API_URL=https://your-life-app.com/api
OPENAI_API_KEY=your_openai_api_key
ENVIRONMENT=production
```

### Conversation History Management

The bot maintains conversation history for each user with the following features:
- **History Limit**: Keeps last 20 messages per user
- **TTL**: Conversations expire after 24 hours of inactivity
- **Context Window**: Uses last 10 messages for OpenAI API calls to manage token usage
- **Privacy**: Each user's history is isolated and automatically cleaned

### OpenAI Models Used

- **GPT-4o-mini**: Main conversational model for natural dialogue (500 tokens max response)
- **GPT-4o-mini**: Intent analysis for detecting lifecycle events (150 tokens max)
- **GPT-4o**: Vision API for product identification from photos (existing feature)

## Security

- Bot token authentication for API calls
- User verification through Telegram ID
- Rate limiting on API endpoints
- Input validation and sanitization

## Error Handling

- Graceful fallback when computer vision fails
- Clear error messages for users
- Logging for debugging and monitoring
- Retry mechanisms for API calls

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test with local setup
5. Submit a pull request

## Support

For issues or questions:
1. Check the Life app documentation
2. Review bot logs for errors
3. Test API endpoints manually
4. Contact support through the Life app