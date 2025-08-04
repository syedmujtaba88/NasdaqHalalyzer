#!/bin/bash

# PostgreSQL Performance Optimization Script for NasdaqHalalyzer
echo "🚀 Applying PostgreSQL Performance Optimizations for NasdaqHalalyzer"
echo "=================================================================="

# Backup current config
echo "📋 Creating backup of current configuration..."
sudo cp /etc/postgresql/17/main/postgresql.conf /etc/postgresql/17/main/postgresql.conf.backup.$(date +%Y%m%d_%H%M%S)

# Apply optimizations
echo "⚙️  Applying performance optimizations..."

sudo tee -a /etc/postgresql/17/main/postgresql.conf > /dev/null << 'EOF'

# ==========================================
# NasdaqHalalyzer Performance Optimizations
# Added $(date)
# ==========================================

# Memory Settings (High Impact for Bulk Operations)
shared_buffers = 256MB                    # 25% of system RAM
work_mem = 64MB                          # Memory for sorting/hashing during bulk inserts
maintenance_work_mem = 256MB             # Memory for maintenance operations
effective_cache_size = 1GB               # Estimate of OS cache size

# WAL (Write-Ahead Logging) Settings (Critical for Bulk Inserts)
wal_buffers = 16MB                       # WAL buffer size - larger for bulk operations
checkpoint_completion_target = 0.9       # Spread checkpoints over time
checkpoint_timeout = 15min               # Checkpoint frequency

# Bulk Loading Optimizations (Essential for Historical Data)
max_wal_size = 2GB                       # Maximum WAL size before checkpoint
min_wal_size = 512MB                     # Minimum WAL size

# Performance Settings
random_page_cost = 1.1                  # SSD-optimized (default 4.0 for HDD)
effective_io_concurrency = 200          # SSD can handle more concurrent I/O

# Connection Settings
max_connections = 100                    # Reasonable for bulk operations

EOF

echo "✅ Configuration updated successfully!"
echo ""
echo "🔄 Restarting PostgreSQL service..."
sudo systemctl restart postgresql@17-main

echo "⏳ Waiting for PostgreSQL to start..."
sleep 5

# Check if PostgreSQL is running
if sudo systemctl is-active --quiet postgresql@17-main; then
    echo "✅ PostgreSQL restarted successfully!"
    echo ""
    echo "📊 New configuration applied:"
    echo "   - shared_buffers: 256MB"
    echo "   - work_mem: 64MB" 
    echo "   - wal_buffers: 16MB"
    echo "   - max_wal_size: 2GB"
    echo "   - And more optimizations..."
    echo ""
    echo "🎯 Expected performance improvement: 5-10x faster bulk inserts"
else
    echo "❌ PostgreSQL failed to restart. Checking logs..."
    sudo journalctl -u postgresql@17-main --no-pager -n 10
    echo ""
    echo "🔙 Restoring backup configuration..."
    sudo cp /etc/postgresql/17/main/postgresql.conf.backup.* /etc/postgresql/17/main/postgresql.conf
    sudo systemctl restart postgresql@17-main
fi
