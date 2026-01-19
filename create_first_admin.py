from pymongo import MongoClient
import bcrypt
from datetime import datetime

def create_first_admin():
    # Connect to MongoDB
    client = MongoClient("mongodb://localhost:27017/")
    db = client["earthscape_db"]
    users_collection = db["users"]
    sessions_collection = db["sessions"]

    # Check if users collection is empty
    if users_collection.count_documents({}) == 0:
        # First admin credentials
        email = "admin@earthscape.ai"
        password = "admin123"  # Default password - change this!
        
        # Hash password
        hashed_password = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())
        
        # Create admin user
        admin_user = {
            "email": email,
            "password": hashed_password.decode('utf-8'),
            "role": "admin",
            "name": "System Administrator",
            "status": "active",
            "created_at": datetime.now(),
            "approved": True,
            "last_login": None
        }
        
        # Insert the admin user
        users_collection.insert_one(admin_user)
        
        print(f"✅ Created first admin user:")
        print(f"   Email: {email}")
        print(f"   Password: {password}")
        print("   Please change the password immediately!")
    else:
        print("✅ Users already exist in the database")
    
    # Create indexes
    users_collection.create_index("email", unique=True)
    users_collection.create_index("role")
    users_collection.create_index("status")
    # feedback_collection.create_index("type")
    # feedback_collection.create_index("priority")
    # feedback_collection.create_index("datetime")
    # feedback_collection.create_index("assigned_to")
    # sessions_collection.create_index("session_token", unique=True)
    # sessions_collection.create_index("expires_at", expireAfterSeconds=3600)
    client.close()
    print("✅ Database indexes created")
    client.close()
if __name__ == "__main__":
    create_first_admin()