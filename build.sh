#!/usr/bin/env bash
set -e
pip install -r requirements.txt
# Only seed if DB doesn't exist
if [ ! -f carprice.db ]; then
  echo "Seeding database..."
  python seed_database.py
  echo "Database seeded!"
fi
