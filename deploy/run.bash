mkdir -p /var/log/celery
touch /var/log/celery/fees_processor.log
touch /var/log/celery/fees_flower.log



echo "Starting Celery worker for college fees processing service..."
echo "Processing queue: fees_processing_queue"




nohup celery -A cnext_backend worker \
    --loglevel=INFO \
    --concurrency=4 \
    --queues=fees_processing_queue \  # Only process fee tasks
    --max-memory-per-child=256000 \  # 256MB memory limit
    > /var/log/celery/fees_processor.log 2>&1 &




nohup celery -A cnext_backend flower --port=5556 > flower.log 2>&1 &

tail -f /var/log/celery/fees_processor.log /var/log/celery/fees_flower.log
