#!/bin/bash
# Setup script for Ubuntu Server
# Run as: sudo bash setup.sh

set -e

echo "=== Installing System Dependencies ==="
apt-get update
apt-get install -y \
    python3 python3-pip python3-venv \
    ffmpeg \
    curl \
    git

echo "=== Installing Ollama ==="
if ! command -v ollama &> /dev/null; then
    curl -fsSL https://ollama.com/install.sh | sh
fi

echo "=== Starting Ollama Service ==="
systemctl enable ollama
systemctl start ollama
sleep 3

echo "=== Pulling Ollama Model ==="
ollama pull llama3.2:3b

echo "=== Creating Python Virtual Environment ==="
cd /opt/yt-bot
python3 -m venv venv
source venv/bin/activate

echo "=== Installing Python Packages ==="
pip install --upgrade pip
pip install \
    yt-dlp \
    ollama \
    google-api-python-client \
    google-auth-oauthlib \
    google-auth-httplib2 \
    pyyaml \
    requests \
    schedule

echo "=== Creating Directories ==="
mkdir -p output temp music logs

echo ""
echo "=== Setup Complete! ==="
echo ""
echo "Next steps:"
echo "1. Set up YouTube API credentials:"
echo "   - Go to https://console.cloud.google.com"
echo "   - Create project > Enable YouTube Data API v3"
echo "   - Create OAuth 2.0 credentials (Desktop App)"
echo "   - Download as 'client_secrets.json' into /opt/yt-bot/"
echo ""
echo "2. (Optional) Add copyright-free MP3 music to /opt/yt-bot/music/"
echo ""
echo "3. Run: source venv/bin/activate && python main.py"
