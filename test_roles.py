from pymongo import MongoClient
import bcrypt

def test_role_system():
    client = MongoClient("mongodb://localhost:27017/")
    db = client["earthscape_db"]
    users_collection = db["users"]
    
    print("🧪 Testing Role System")
    print("=" * 50)
    
    # Create test users if they don't exist
    test_users = [
        {
            "email": "admin@earthscape.ai",
            "password": bcrypt.hashpw("admin123".encode('utf-8'), bcrypt.gensalt()).decode('utf-8'),
            "role": "admin",
            "name": "Test Admin",
            "status": "active",
            "approved": True
        },
        {
            "email": "analyst@earthscape.ai",
            "password": bcrypt.hashpw("analyst123".encode('utf-8'), bcrypt.gensalt()).decode('utf-8'),
            "role": "analyst",
            "name": "Test Analyst",
            "status": "active",
            "approved": True
        },
        {
            "email": "viewer@earthscape.ai",
            "password": bcrypt.hashpw("viewer123".encode('utf-8'), bcrypt.gensalt()).decode('utf-8'),
            "role": "viewer",
            "name": "Test Viewer",
            "status": "active",
            "approved": True
        }
    ]
    
    for user in test_users:
        existing = users_collection.find_one({"email": user["email"]})
        if not existing:
            users_collection.insert_one(user)
            print(f"✅ Created test user: {user['email']} ({user['role']})")
        else:
            print(f"📋 User exists: {user['email']} ({existing['role']})")
    
    print("\n🔍 Testing Role Permissions:")
    print("-" * 30)
    
    # Test permission logic
    def test_permission(user_role, required_role):
        if user_role == "admin":
            return True
        elif user_role == "analyst":
            return required_role in ["analyst", "viewer"]
        elif user_role == "viewer":
            return required_role == "viewer"
        return False
    
    # Test cases
    test_cases = [
        ("admin", "admin", True),
        ("admin", "analyst", True),
        ("admin", "viewer", True),
        ("analyst", "admin", False),
        ("analyst", "analyst", True),
        ("analyst", "viewer", True),
        ("viewer", "admin", False),
        ("viewer", "analyst", False),
        ("viewer", "viewer", True),
    ]
    
    for user_role, required_role, expected in test_cases:
        result = test_permission(user_role, required_role)
        status = "✅ PASS" if result == expected else "❌ FAIL"
        print(f"{status} {user_role} -> {required_role}: {result} (expected: {expected})")
    
    client.close()

if __name__ == "__main__":
    test_role_system()