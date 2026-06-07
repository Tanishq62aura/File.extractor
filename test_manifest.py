import sqlite3
import os

db_path = r"C:\Users\prach\Apple\MobileSync\Backup\90e68f40ed1b5cb1e9dba220ceee9a9974c19eb1\Manifest.db"

if not os.path.exists(db_path):
    print("Manifest.db not found!")
    exit(1)

try:
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
    tables = cursor.fetchall()
    print("Successfully connected! Tables found in Manifest.db:")
    for t in tables:
        print(f" - {t[0]}")
    
    # Try to query the Files table
    cursor.execute("SELECT count(*) FROM Files;")
    count = cursor.fetchone()[0]
    print(f"Total files in backup database: {count}")
    
    # Show sample records
    cursor.execute("SELECT fileID, domain, relativePath, flags FROM Files LIMIT 5;")
    for row in cursor.fetchall():
        print(row)
        
except Exception as e:
    print(f"Error reading database: {e}")
    print("If it's encrypted or corrupted, this error is expected.")
