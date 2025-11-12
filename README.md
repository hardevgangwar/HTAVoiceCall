# Voice Chatbot Web Application

A complete voice-to-voice chatbot web application that integrates with Azure Voice Live API.

## Features

- 🎤 **Voice Recording**: Record your voice directly in the browser
- 🔊 **Voice Playback**: Listen to AI responses with high-quality audio
- 💬 **Real-time Chat**: See both voice transcripts and text responses
- 🎨 **Modern UI**: Beautiful, responsive interface with audio visualizer
- 🔄 **Real-time Communication**: WebSocket-based communication for instant responses

## Prerequisites

- Python 3.8 or higher
- Azure Voice Live API credentials
- Modern web browser with microphone access

## Setup

1. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

2. **Configure Environment Variables**
   
   Create a `.env` file in the project root with your Azure credentials:
   ```env
   AZURE_VOICELIVE_ENDPOINT=https://your-endpoint.azure.com/
   AI_FOUNDRY_AGENT_ID=your-agent-id
   AI_FOUNDRY_PROJECT_NAME=your-project-name
   AZURE_VOICELIVE_API_VERSION=2025-10-01
   AZURE_VOICELIVE_API_KEY=your-api-key
   AZURE_CLIENT_ID=your-client-id
   AZURE_CLIENT_SECRET=your-client-secret
   AZURE_TENANT_ID=your-tenant-id
   ```

3. **Run the Application**
   ```bash
   python webapp.py
   ```

4. **Open in Browser**
   
   Navigate to: `http://localhost:5000`

## Usage

1. **Start Session**: Click "Start Session" to initialize the voice chatbot
2. **Record**: Click "Record" and speak your message
3. **Stop**: Click "Stop" when you're done speaking
4. **Listen**: The AI will respond with both text and voice
5. **Repeat**: Continue the conversation naturally

## Browser Requirements

- **Chrome/Edge**: Full support with WebRTC
- **Firefox**: Full support with WebRTC
- **Safari**: Limited support (may need additional configuration)
- **Microphone Access**: Required for voice recording

## File Structure

```
voice-live-quickstart/
├── webapp.py              # Main Flask application
├── templates/
│   └── index.html         # Web interface
├── logs/                  # Application logs
├── requirements.txt       # Python dependencies
├── .env                   # Environment variables (create this)
└── voice-live-agents-quickstart.py  # Original console version
```

## Troubleshooting

### Microphone Issues
- Ensure browser has microphone permissions
- Check if microphone is being used by other applications
- Try refreshing the page and granting permissions again

### Connection Issues
- Verify your Azure credentials in the `.env` file
- Check if the Azure Voice Live endpoint is accessible
- Review the application logs in the `logs/` directory

### Audio Playback Issues
- Ensure your browser supports Web Audio API
- Check if audio is muted or volume is low
- Try using a different browser

## Development

The application consists of:

- **Backend**: Flask server with SocketIO for real-time communication
- **Frontend**: HTML/CSS/JavaScript with WebRTC for audio handling
- **Integration**: Azure Voice Live API for AI voice processing

## Security Notes

- Keep your `.env` file secure and never commit it to version control
- Use HTTPS in production environments
- Consider implementing authentication for production use

## Support

For issues related to:
- **Azure Voice Live API**: Check Azure documentation
- **Web Application**: Review browser console and server logs
- **Audio Processing**: Verify browser compatibility and permissions
