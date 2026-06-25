#!/bin/bash
# BookmarkHub AI Organizer 服务管理

APP_DIR="/root/bookmarkhub-ai-organizer"
PID_FILE="$APP_DIR/server.pid"
LOG_FILE="$APP_DIR/server.log"
PORT=18903

cd "$APP_DIR" || exit 1

is_running() {
    if [ -f "$PID_FILE" ]; then
        local pid=$(cat "$PID_FILE")
        if ps -p "$pid" > /dev/null 2>&1; then
            return 0
        fi
    fi
    return 1
}

start() {
    if is_running; then
        echo "Service is already running (pid=$(cat $PID_FILE))"
        return 1
    fi
    echo "Starting BookmarkHub AI Organizer on port $PORT..."
    nohup python3 -u main.py > "$LOG_FILE" 2>&1 &
    echo $! > "$PID_FILE"
    sleep 2
    if is_running; then
        echo "✅ Started (pid=$(cat $PID_FILE))"
        echo "   Health: http://127.0.0.1:$PORT/api/health"
        echo "   Docs:   http://127.0.0.1:$PORT/docs"
    else
        echo "❌ Failed to start. See log:"
        tail -20 "$LOG_FILE"
        return 1
    fi
}

stop() {
    if ! is_running; then
        echo "Service is not running"
        return 1
    fi
    local pid=$(cat "$PID_FILE")
    echo "Stopping pid=$pid..."
    kill "$pid"
    sleep 1
    if ps -p "$pid" > /dev/null 2>&1; then
        kill -9 "$pid"
    fi
    rm -f "$PID_FILE"
    echo "✅ Stopped"
}

restart() {
    stop
    sleep 1
    start
}

status() {
    if is_running; then
        echo "✅ Running (pid=$(cat $PID_FILE), port=$PORT)"
        curl -s "http://127.0.0.1:$PORT/api/health" 2>/dev/null | head -c 200
        echo
    else
        echo "❌ Not running"
    fi
}

logs() {
    if [ -f "$LOG_FILE" ]; then
        tail -50 "$LOG_FILE"
    else
        echo "No log file"
    fi
}

case "${1:-status}" in
    start)   start ;;
    stop)    stop ;;
    restart) restart ;;
    status)  status ;;
    logs)    logs ;;
    *)       echo "Usage: $0 {start|stop|restart|status|logs}"; exit 1 ;;
esac
