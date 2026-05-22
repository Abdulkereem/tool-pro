#!/bin/bash
set -e

echo "=== Tool Pro Deployment ==="
echo ""

# Config
APP_NAME="toolpro"
PORT=${PORT:-5000}
WORKERS=${WORKERS:-2}

# Check if Docker is available
if command -v docker &> /dev/null; then
    echo "[1/3] Building Docker image..."
    docker build -t $APP_NAME .

    echo "[2/3] Stopping existing container (if any)..."
    docker rm -f $APP_NAME 2>/dev/null || true

    echo "[3/3] Starting container on port $PORT..."
    docker run -d \
        --name $APP_NAME \
        -p $PORT:5000 \
        -v "$(pwd)/static/uploads:/app/static/uploads" \
        --restart unless-stopped \
        $APP_NAME

    echo ""
    echo "Deployed! App running at http://localhost:$PORT"
else
    echo "Docker not found. Deploying with gunicorn..."
    pip install gunicorn
    echo "Starting gunicorn with $WORKERS workers on port $PORT..."
    gunicorn -w $WORKERS -b 0.0.0.0:$PORT app:app
fi
